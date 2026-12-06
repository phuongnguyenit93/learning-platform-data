# Deoptimization và khôi phục trạng thái để tiếp tục thực thi

JIT compiler có thể tạo mã máy rất nhanh bằng cách dựa trên những giả định được quan sát trong lúc ứng dụng chạy. Ví dụ, một vị trí gọi phương thức có thể gần như luôn nhận cùng một kiểu đối tượng, hoặc tại thời điểm biên dịch một lớp chưa có lớp con nào khác. Các giả định đó giúp compiler inline lời gọi, loại bỏ nhánh tổng quát hoặc bỏ một số kiểm tra.

Nhưng hành vi của chương trình có thể thay đổi. Một kiểu đối tượng mới có thể xuất hiện, một lớp con mới có thể được nạp, hoặc một nhánh hiếm gặp có thể được thực thi. Khi mã máy đã tối ưu không còn phù hợp với trạng thái thực tế, JVM cần quay về cách thực thi tổng quát mà vẫn giữ đúng ngữ nghĩa chương trình. Cơ chế đó gọi là **deoptimization**.

Deoptimization không đơn giản là dừng JIT hay chạy lại toàn bộ phương thức từ đầu. JVM phải khôi phục trạng thái logic của chương trình tại một điểm bytecode thích hợp: các biến cục bộ, operand stack, các frame đã được inline và cả những object mà compiler từng loại bỏ việc cấp phát vật lý. Sau khi khôi phục, JVM có thể tiếp tục bằng interpreter hoặc mã ít tối ưu hơn, thu thập thêm profile rồi biên dịch lại.

Bài học này thuộc phần Tối ưu và hoàn nguyên của module RUNTIME_JVM_RUNTIME. Hiểu deoptimization giúp giải thích vì sao JIT có thể tối ưu theo profile nhưng vẫn bảo toàn tính đúng đắn, vì sao một phương thức có thể được biên dịch nhiều lần và vì sao log biên dịch đôi khi có các sự kiện uncommon trap hoặc trạng thái made not entrant.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa speculative optimization, deoptimization và tính đúng đắn của chương trình.
- Nhận biết các nguyên nhân thường khiến mã máy đã biên dịch không còn phù hợp.
- Mô tả cách JVM tái tạo local variables, operand stack và các frame đã inline.
- Giải thích vì sao object đã được scalar replacement vẫn có thể được materialize khi deoptimization xảy ra.
- Phân biệt deoptimization với Java exception, OSR và việc vô hiệu hóa mã biên dịch.
- Đọc một số dấu hiệu JIT trong PrintCompilation, compilation log và JFR.
- Điều tra tác động của deoptimization mà không vội kết luận rằng mọi lần deopt đều là lỗi hiệu năng.

## 1. Vì sao JIT cần khả năng deoptimization?

Bytecode Java mô tả hành vi tổng quát của chương trình. JIT compiler có thể tạo mã máy nhanh hơn bằng cách chuyên biệt hóa đường thực thi theo dữ liệu runtime. Tuy nhiên, mã chuyên biệt hóa chỉ đúng khi các giả định mà nó dựa vào vẫn còn hiệu lực.

Ví dụ, một interface có thể có nhiều implementation:

~~~java
interface PriceRule {
    int apply(int price);
}

final class DiscountRule implements PriceRule {
    public int apply(int price) {
        return price - 10;
    }
}

final class TaxRule implements PriceRule {
    public int apply(int price) {
        return price + 5;
    }
}

int calculate(PriceRule rule, int price) {
    return rule.apply(price);
}
~~~

Trong giai đoạn đầu, call site trong calculate có thể chỉ nhận DiscountRule. Profile runtime ghi nhận kiểu receiver đó. JIT có thể inline DiscountRule.apply vào calculate và tạo guard để kiểm tra kiểu receiver trước khi chạy phần mã chuyên biệt.

Sau đó, ứng dụng truyền TaxRule vào cùng call site. Giả định “chỉ có DiscountRule” không còn đúng. JVM phải chuyển sang đường thực thi tổng quát hoặc một phiên bản mã phù hợp hơn.

Không có deoptimization, JVM sẽ phải từ chối những tối ưu dựa trên profile hoặc có nguy cơ thực thi sai ngữ nghĩa khi giả định thay đổi. Deoptimization cho phép JIT tối ưu mạnh cho trường hợp phổ biến mà vẫn xử lý chính xác trường hợp khác.

### 1.1. Tối ưu suy đoán (speculative optimization)

Speculative optimization là tối ưu dựa trên một giả định được profile hoặc trạng thái runtime hỗ trợ. Một số ví dụ:

- Một call site thường chỉ nhận một kiểu receiver (monomorphic).
- Một call site thường nhận một số ít kiểu receiver (polymorphic).
- Một lớp hiện chưa có lớp con nào khác và compiler có thể dựa vào class hierarchy.
- Một nhánh điều kiện thường đi theo một hướng.
- Một kiểu dữ liệu hoặc giá trị thường có đặc điểm ổn định trong workload.

JIT có thể tạo mã nhanh cho trường hợp dự kiến và đặt guard hoặc dependency để phát hiện khi giả định không còn đúng.

### 1.2. Guard và dependency

Hai cơ chế thường gặp:

- **Guard:** kiểm tra một điều kiện ngay trong mã máy, ví dụ receiver có đúng kiểu đã được tối ưu hay không. Nếu guard thất bại, luồng thực thi có thể đi vào uncommon trap hoặc đường xử lý tổng quát.
- **Dependency:** compiler ghi nhận mã đã biên dịch phụ thuộc vào một điều kiện runtime, chẳng hạn giả định về class hierarchy. Khi điều kiện thay đổi, JVM có thể vô hiệu hóa phiên bản mã liên quan.

Guard thường kiểm tra tại vị trí thực thi; dependency có thể khiến mã được đánh dấu không còn phù hợp khi trạng thái runtime thay đổi. Cả hai đều giúp JVM không phải giả định một hành vi quan sát trong quá khứ sẽ luôn đúng.

## 2. Deoptimization là gì?

Deoptimization là quá trình chuyển việc thực thi khỏi mã máy đã tối ưu sang một biểu diễn thực thi tổng quát hơn, thường là interpreter hoặc một phiên bản mã ít tối ưu hơn. Mục tiêu là tiếp tục chương trình từ trạng thái logic tương đương với trạng thái mà bytecode quy định.

Quá trình này thường gồm các ý chính:

1. JVM phát hiện mã máy không còn phù hợp với một giả định hoặc cần chuyển về trạng thái bytecode.
2. Runtime xác định điểm deoptimization và thông tin trạng thái được compiler lưu kèm mã máy.
3. JVM tái tạo các frame logic, biến cục bộ, operand stack và trạng thái cần thiết.
4. Những object đã được tối ưu khỏi heap có thể được tạo lại nếu trạng thái tiếp tục thực thi cần chúng.
5. JVM tiếp tục tại bytecode index (BCI) thích hợp bằng interpreter hoặc đường thực thi phù hợp.
6. Profile có thể được cập nhật; phương thức có thể được biên dịch lại sau đó.

Deoptimization là một cơ chế nội bộ của JVM. Ứng dụng Java thông thường không nhận một exception chỉ vì một phương thức bị deoptimize.

### 2.1. Deoptimization không có nghĩa chạy lại toàn bộ phương thức

JVM phải tiếp tục tại điểm bytecode tương ứng, không khởi động lại phương thức từ đầu một cách tùy tiện. Nếu phương thức đã thực hiện thao tác ghi dữ liệu, gửi request hoặc cập nhật trạng thái, việc chạy lại từ đầu có thể lặp tác dụng phụ và làm thay đổi hành vi chương trình.

Vì vậy, compiler lưu metadata đủ để runtime biết trạng thái logic tại các điểm có thể deoptimize. JVM chọn điểm tiếp tục hoặc điểm thực thi lại phù hợp để bảo toàn ngữ nghĩa và không làm mất hay lặp các thao tác đã hoàn tất.

## 3. Những tình huống thường dẫn đến deoptimization

Không phải mọi deoptimization đều có cùng nguyên nhân. Một số tình huống thường gặp trên HotSpot:

### 3.1. Kiểu receiver mới xuất hiện

Một call site ban đầu chỉ thấy một implementation. JIT inline phương thức đó và đặt guard cho kiểu receiver. Khi implementation khác xuất hiện, guard không còn đúng.

~~~java
interface Renderer {
    int render(int value);
}

final class FastRenderer implements Renderer {
    public int render(int value) {
        return value * 2;
    }
}

final class SafeRenderer implements Renderer {
    public int render(int value) {
        return Math.max(0, value);
    }
}

static int renderValue(Renderer renderer, int value) {
    return renderer.render(value);
}
~~~

Nếu workload warmup chỉ dùng FastRenderer, JIT có thể chuyên biệt hóa call site. Khi SafeRenderer được truyền vào, JVM cần xử lý trường hợp mới. Tùy profile, compiler và trạng thái mã máy, runtime có thể đi qua uncommon trap, deoptimize frame hoặc dùng đường dispatch tổng quát.

Việc này không được bảo đảm xảy ra trong mọi lần chạy của ví dụ. JIT có thể chọn chiến lược khác, vì vậy cần dùng log hoặc JFR để xác nhận hành vi thực tế.

### 3.2. Class hierarchy thay đổi

Compiler có thể dựa vào class hierarchy analysis (CHA) để tối ưu một lời gọi virtual khi tại thời điểm biên dịch chưa có lớp con hoặc implementation nào làm thay đổi tập đích có thể gọi.

Nếu sau đó một lớp mới được nạp và làm mất giả định CHA, JVM có thể đánh dấu mã máy phụ thuộc là không còn phù hợp (not entrant). Những frame đang thực thi mã cũ có thể cần được deoptimize tại điểm runtime thích hợp; các lời gọi mới sẽ không đi vào phiên bản mã đã bị vô hiệu hóa.

Điều này đặc biệt đáng chú ý trong ứng dụng plugin, container hoặc hệ thống nạp lớp động. Việc nạp một lớp mới có thể làm thay đổi những giả định mà JIT đã dùng trước đó.

### 3.3. Nhánh hiếm gặp hoặc uncommon path được thực thi

Nếu profile cho thấy một nhánh gần như không bao giờ xảy ra, JIT có thể tối ưu đường phổ biến và chuyển nhánh hiếm sang uncommon trap. Khi nhánh hiếm thực sự xảy ra, runtime khôi phục trạng thái bytecode để thực hiện đường tổng quát.

Ví dụ, một phương thức xử lý gần như toàn bộ input hợp lệ nhưng đôi khi gặp trường hợp biên. JIT có thể tối ưu đường phổ biến, còn trường hợp biên được xử lý qua đường chậm hơn.

### 3.4. Giả định về kiểu hoặc trạng thái không còn hợp lệ

Các guard và dependency có thể dựa trên kiểu thực tế, class hierarchy, trạng thái liên kết hoặc những giả định nội bộ khác. Khi điều kiện thay đổi, JVM có thể deoptimize hoặc vô hiệu hóa mã máy liên quan.

Không nên suy luận nguyên nhân chỉ từ việc thấy một phương thức xuất hiện nhiều lần trong log. Cần xem reason, action, compile ID, tier và ngữ cảnh runtime.

### 3.5. Công cụ chẩn đoán hoặc thay đổi runtime

Một số hoạt động như debugger, JVMTI hoặc cơ chế thay đổi lớp có thể yêu cầu JVM đưa mã đã biên dịch về trạng thái dễ quan sát hoặc cần biên dịch lại. Hành vi cụ thể phụ thuộc công cụ và phiên bản JVM.

Vì vậy, khi so sánh JIT trong môi trường debug với production, cần tính đến việc công cụ quan sát có thể làm thay đổi hoạt động biên dịch và tối ưu.

## 4. JVM khôi phục trạng thái thực thi như thế nào?

Đây là phần cốt lõi của deoptimization. Mã máy đã tối ưu không nhất thiết giữ nguyên mọi biến Java trong một vị trí dễ đọc:

- Một biến cục bộ có thể nằm trong thanh ghi CPU.
- Hai biến có thể dùng chung một giá trị sau tối ưu hóa.
- Một biến có thể bị loại bỏ hoàn toàn vì không còn ảnh hưởng kết quả.
- Nhiều phương thức có thể được inline thành một khối mã máy.
- Một object có thể được thay bằng các giá trị riêng lẻ thay vì cấp phát object thật.

Để quay về bytecode, JVM cần tái tạo trạng thái logic mà chương trình Java yêu cầu.

### 4.1. Metadata mô tả trạng thái tại các điểm deoptimization

Compiler lưu thông tin gỡ lỗi và mô tả frame (debug information / scope information) gắn với mã máy. Metadata này liên hệ trạng thái máy với trạng thái bytecode:

- Phương thức và bytecode index (BCI) tương ứng.
- Giá trị biến cục bộ.
- Giá trị trên operand stack.
- Quan hệ giữa các frame đã được inline.
- Trạng thái object logic và thông tin cần để materialize object.
- Trạng thái monitor cần thiết để tiếp tục đúng ngữ nghĩa đồng bộ hóa.

Thông tin này không chỉ dành cho debugger. Nó còn giúp runtime tái tạo frame khi deoptimization xảy ra.

### 4.2. Khôi phục local variables và operand stack

Xét phương thức:

~~~java
int calculate(int base, int factor) {
    int adjusted = base + 3;
    int result = adjusted * factor;
    return result;
}
~~~

Compiler có thể giữ base, adjusted hoặc result trong thanh ghi, hoặc gộp các phép tính thành một biểu thức máy. Khi deoptimization cần quay lại interpreter, JVM phải tái tạo các giá trị biến cục bộ và operand stack theo trạng thái bytecode tại điểm tiếp tục.

Không nhất thiết mọi biến nguồn đều có giá trị cần khôi phục. Nếu một biến không còn sống (dead) tại điểm đó, runtime không cần tái tạo nó. Điều cần bảo đảm là mọi giá trị mà bytecode tiếp tục sử dụng đều có trạng thái đúng.

### 4.3. Khôi phục các frame đã inline

Inlining có thể làm nhiều lời gọi phương thức biến mất khỏi call stack vật lý. Ví dụ:

~~~java
int normalize(int value) {
    return Math.abs(value);
}

int score(int value) {
    return normalize(value) + 10;
}
~~~

Nếu normalize được inline vào score, mã máy có thể không còn một frame vật lý riêng cho normalize. Nhưng về mặt logic, chương trình vẫn có các bước thực thi tương ứng với cả hai phương thức.

Khi deoptimization xảy ra tại vùng mã đã inline, JVM có thể dùng metadata để tái tạo các frame logic đã bị gộp. Thread có thể quay lại interpreter với stack frame tương ứng với score và normalize, tại BCI phù hợp.

Đây là lý do stack trace hoặc thông tin debugger sau deoptimization có thể phản ánh cấu trúc phương thức nguồn dù mã máy đã inline chúng.

### 4.4. Materialize object đã được scalar replacement

Escape analysis có thể giúp JIT loại bỏ cấp phát một object nếu compiler chứng minh object không thoát khỏi phạm vi cần thiết. Thay vì tạo object heap, compiler có thể giữ các trường của nó thành các scalar value riêng lẻ.

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu JIT scalar-replace Point, object có thể không tồn tại vật lý trên heap trong đường mã tối ưu. Nhưng khi deoptimization cần tiếp tục tại một điểm mà object phải được quan sát hoặc sử dụng như object thật, JVM có thể **materialize** nó:

1. Dùng metadata để xác định lớp Point.
2. Khôi phục các trường x và y từ giá trị scalar đang có.
3. Cấp phát object nếu cần.
4. Điền các trường bằng giá trị logic đúng.
5. Đưa tham chiếu object vào frame được khôi phục.

Nhờ vậy, một object từng bị loại bỏ về mặt vật lý vẫn có thể xuất hiện đúng lúc khi runtime cần quay lại ngữ nghĩa bytecode.

Không phải mọi deoptimization đều phải materialize object. Chỉ những object logic cần thiết cho trạng thái tiếp tục hoặc quan sát runtime mới cần được tái tạo.

### 4.5. Giữ đúng trạng thái monitor và đồng bộ hóa

JIT có thể tối ưu một số thao tác khóa khi chứng minh được việc loại bỏ hoặc gộp khóa là an toàn. Khi deoptimization xảy ra, runtime vẫn phải bảo toàn ngữ nghĩa synchronized và trạng thái monitor cần thiết.

Compiler/runtime vì vậy phải theo dõi thông tin khóa trong metadata và khôi phục trạng thái đồng bộ hóa tương ứng. Deoptimization không được làm mất một monitor mà chương trình logic đang giữ hoặc tạo ra một lần nhả/nhận khóa sai thứ tự.

Đây là một trong các lý do việc khôi phục trạng thái phải dựa trên metadata chính xác, không thể chỉ nhảy về một dòng mã nguồn gần đúng.

## 5. Tiếp tục thực thi ở đâu sau deoptimization?

JVM tiếp tục tại một vị trí bytecode phù hợp với trạng thái đã khôi phục. Điểm đó thường được mô tả bằng BCI (bytecode index) của phương thức.

Tùy nguyên nhân, runtime có thể:

- Tiếp tục bằng interpreter tại BCI đã xác định.
- Tiếp tục ở đường thực thi tổng quát hơn sau khi guard thất bại.
- Chạy lại một thao tác bytecode nếu thao tác đó chưa được thực hiện theo ngữ nghĩa chương trình.
- Chuyển sang một phiên bản mã biên dịch khác nếu có phiên bản phù hợp.

JVM phải bảo toàn các tác dụng phụ đã xảy ra. Ví dụ, nếu một lời gọi I/O đã hoàn tất trước điểm deoptimization, runtime không được thực thi lại lời gọi đó chỉ vì quay về interpreter.

### 5.1. Safepoint và điểm chuyển trạng thái

JVM cần một trạng thái nhất quán để kiểm tra frame và khôi phục dữ liệu. HotSpot sử dụng các điểm mà runtime có thể phối hợp trạng thái thread, thường gắn với safepoint hoặc cơ chế deoptimization tại vị trí phù hợp.

Không nên hiểu điều này thành “mọi deoptimization đều dừng toàn bộ ứng dụng trong một khoảng dài”. Chi phí và cách phối hợp phụ thuộc nguyên nhân, số frame cần xử lý, số thread liên quan và phiên bản HotSpot.

### 5.2. Deoptimization ở frame hiện tại và frame gọi

Nếu mã được inline, trạng thái cần khôi phục có thể bao gồm nhiều frame logic. Nếu một phương thức đang chạy trong mã máy tối ưu gọi phương thức khác, điểm deoptimization có thể yêu cầu khôi phục một phần chuỗi frame đang hoạt động.

Vì vậy, deoptimization không nhất thiết chỉ ảnh hưởng một phương thức được gọi tên trong log. Nó có thể liên quan đến các frame đang nằm trong chuỗi mã đã inline hoặc phụ thuộc vào nmethod bị vô hiệu hóa.

## 6. Deoptimization, uncommon trap và invalidation

Các thuật ngữ này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa |
|---|---|
| Speculative optimization | Tối ưu dựa trên giả định từ profile hoặc trạng thái runtime |
| Guard failure | Điều kiện kiểm tra giả định không còn đúng tại vị trí thực thi |
| Uncommon trap | Đường xử lý runtime dành cho tình huống hiếm hoặc giả định tối ưu bị phá vỡ |
| Deoptimization | Chuyển khỏi mã máy tối ưu và khôi phục trạng thái bytecode |
| Invalidation | Đánh dấu mã biên dịch không còn hợp lệ/không nên được dùng cho lời gọi mới do dependency thay đổi |
| Recompilation | Biên dịch lại dựa trên profile hoặc trạng thái mới |

Một uncommon trap có thể dẫn đến deoptimization. Invalidation có thể khiến mã không còn được dùng cho các lần gọi mới và có thể cần deoptimize frame đang hoạt động. Tuy nhiên, không phải mọi invalidation đều đồng nghĩa tất cả frame bị chuyển ngay lập tức, và không phải mọi deoptimization đều bắt nguồn từ một guard failure giống nhau.

### 6.1. made not entrant và made zombie

Trong log biên dịch HotSpot, có thể gặp các trạng thái:

- **made not entrant:** phiên bản mã biên dịch không còn được chọn cho những lần vào mới. Các frame đang sử dụng nó có thể vẫn tồn tại trong một khoảng thời gian hoặc được xử lý theo cơ chế deoptimization phù hợp.
- **made zombie:** phiên bản mã không còn được sử dụng và có thể được thu hồi khi các điều kiện runtime cho phép.

Không nên đọc made not entrant như “phương thức đã bị xóa khỏi chương trình”. Bytecode và phương thức Java vẫn tồn tại; chỉ phiên bản mã máy cụ thể không còn là lựa chọn cho lời gọi mới.

## 7. Ví dụ minh họa profile thay đổi

Ví dụ dưới đây cố tình tạo một call site nhận nhiều implementation theo hai giai đoạn:

~~~java
interface Formatter {
    String format(int value);
}

final class CompactFormatter implements Formatter {
    public String format(int value) {
        return "v=" + value;
    }
}

final class VerboseFormatter implements Formatter {
    public String format(int value) {
        return "value is " + value;
    }
}

public class ProfileChange {
    static String render(Formatter formatter, int value) {
        return formatter.format(value);
    }

    public static void main(String[] args) {
        Formatter compact = new CompactFormatter();
        Formatter verbose = new VerboseFormatter();

        for (int i = 0; i < 2_000_000; i++) {
            render(compact, i);
        }

        System.out.println(render(verbose, 42));
    }
}
~~~

Trong một lần chạy HotSpot cụ thể:

1. Giai đoạn lặp có thể làm render và call site trở nên nóng.
2. Profile có thể cho thấy CompactFormatter là kiểu receiver chủ yếu.
3. JIT có thể inline CompactFormatter.format với guard.
4. Lời gọi cuối dùng VerboseFormatter và làm giả định về receiver không còn đúng.
5. JVM có thể đi qua uncommon trap/deoptimization hoặc dùng một đường dispatch phù hợp khác.

Không bảo đảm 2.000.000 lần lặp luôn khiến phương thức lên một tier cụ thể, hoặc lời gọi cuối luôn tạo deoptimization. Kết quả phụ thuộc JDK, compiler policy, profile và các tối ưu khác. Mục đích của ví dụ là tạo tình huống để quan sát, không phải bài kiểm thử xác định deoptimization.

## 8. Tác động hiệu năng của deoptimization

Deoptimization có chi phí vì JVM phải chuyển trạng thái và có thể quay về interpreter hoặc mã ít tối ưu hơn. Tác động có thể gồm:

- Tăng latency tại thời điểm trap hoặc chuyển frame.
- Tạm thời giảm throughput khi phần code tiếp tục chạy bằng interpreter.
- Chi phí materialize object hoặc khôi phục frame.
- Chi phí profiling lại và biên dịch lại.
- Tăng hoạt động compiler thread và sử dụng code cache nếu phương thức được biên dịch nhiều lần.

Tuy nhiên, deoptimization là một phần bình thường của JIT. Một vài lần deopt trong warmup hoặc khi workload thay đổi không tự động chứng minh có vấn đề.

Điều đáng quan tâm là:

- Một phương thức có deopt lặp lại với cùng lý do hay không.
- Workload có liên tục thay đổi kiểu receiver hoặc class hierarchy không.
- Mã có liên tục bị biên dịch, vô hiệu hóa và biên dịch lại không.
- Các sự kiện đó có tương quan với latency hoặc CPU bất thường không.
- Deoptimization có xảy ra trên đường code quan trọng hay chỉ ở một nhánh hiếm.

## 9. Quan sát deoptimization trên HotSpot

Để điều tra, cần kết hợp log compilation, compilation log chi tiết, JFR và workload đại diện. Các cờ dưới đây gắn với HotSpot; kiểm tra tài liệu JDK đang dùng vì khả năng hỗ trợ và định dạng có thể thay đổi.

### 9.1. PrintCompilation

Có thể bật log biên dịch:

~~~bash
java -XX:+PrintCompilation -jar application.jar
~~~

Output thường hiển thị compile ID, tier, phương thức, kích thước mã hoặc dấu hiệu OSR và trạng thái phiên bản mã. Một số dòng có thể cho thấy phương thức được đánh dấu made not entrant.

PrintCompilation hữu ích để biết phương thức nào được biên dịch và khi nào trạng thái mã thay đổi. Tuy nhiên, nó không phải lúc nào cũng cung cấp đầy đủ reason của từng deoptimization.

### 9.2. LogCompilation

HotSpot có thể ghi compilation log chi tiết hơn:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=hotspot-compilation.xml -jar application.jar
~~~

File log có thể chứa thông tin về compilation task, profile, uncommon trap, reason và action. Cấu trúc log có thể rất lớn và thay đổi theo phiên bản.

Khi phân tích, tìm:

- Tên phương thức và compile ID.
- Tier và loại compilation.
- Các entry uncommon trap.
- Reason cho trap và action runtime.
- Thời điểm phương thức bị made not entrant hoặc được biên dịch lại.

Không nên parse XML bằng một giả định cố định về thứ tự phần tử hoặc tên reason. Hãy dùng tài liệu/công cụ phù hợp với phiên bản HotSpot đã tạo log.

### 9.3. JFR

Java Flight Recorder có thể ghi các sự kiện compilation và deoptimization tùy JDK, recording profile và cấu hình event:

~~~bash
jcmd <pid> JFR.start name=jit-analysis settings=profile duration=60s filename=jit-analysis.jfr
~~~

Sau khi recording hoàn tất, có thể xem metadata event:

~~~bash
jfr metadata jit-analysis.jfr
~~~

Nếu recording có event deoptimization, có thể lọc:

~~~bash
jfr print --events jdk.Deoptimization jit-analysis.jfr
~~~

Tên event và các trường cụ thể phụ thuộc phiên bản JDK. Hãy kiểm tra metadata của chính file recording trước khi giả định event tồn tại. JFR giúp đặt hoạt động deoptimization vào mốc thời gian cùng compilation, CPU, GC và thread activity.

### 9.4. jcmd và code cache

Với HotSpot, có thể xem các lệnh runtime hỗ trợ:

~~~bash
jcmd <pid> help
~~~

Một số phiên bản cung cấp:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

Các lệnh này giúp xem hàng đợi biên dịch và tình trạng code cache. Chúng không thay thế log deoptimization nhưng có thể giúp phát hiện compiler queue hoặc code cache đang tạo áp lực.

## 10. Đọc một chuỗi sự kiện JIT

Khi log cho thấy một phương thức được biên dịch rồi bị vô hiệu hóa, hãy ghép các sự kiện theo compile ID và thời gian:

~~~text
Profile tích lũy
      |
      v
Compile method ở tier thấp/cao
      |
      v
Mã máy được dùng
      |
      v
Giả định không còn đúng hoặc uncommon path xuất hiện
      |
      v
Trap / deoptimization / invalidation
      |
      v
Khôi phục frame và tiếp tục bằng đường tổng quát
      |
      v
Profile cập nhật
      |
      v
Có thể recompilation với profile mới
~~~

Khi đọc log, đừng chỉ tìm từ khóa deopt. Cần hỏi:

1. Phương thức nào bị ảnh hưởng?
2. Mã được biên dịch ở tier nào?
3. Deoptimization có liên quan OSR hay entry point thông thường?
4. Reason cho uncommon trap hoặc invalidation là gì?
5. Mã cũ có bị made not entrant không?
6. Phương thức có được biên dịch lại sau đó không?
7. Thời điểm này có tương quan với latency, CPU hoặc thay đổi workload không?

## 11. Phân biệt deoptimization với các hiện tượng khác

| Hiện tượng | Bản chất | Dấu hiệu chính |
|---|---|---|
| Java exception | Luồng điều khiển chương trình xử lý một điều kiện lỗi hoặc ngoại lệ | Exception object, stack trace và cơ chế catch/finally |
| Deoptimization | JVM chuyển từ mã máy tối ưu về trạng thái thực thi tổng quát hơn | Trap, deopt event, frame reconstruction |
| OSR | Chuyển frame đang chạy từ interpreter/mức mã này sang mã biên dịch tại loop entry | OSR compilation và điểm vào đặc biệt |
| Invalidation | Mã biên dịch không còn được dùng do dependency/giả định thay đổi | made not entrant hoặc trạng thái tương tự |
| Recompilation | Tạo phiên bản mã máy mới dựa trên profile hoặc chính sách hiện tại | Compile task mới và compile ID mới |
| Thread scheduling | Hệ điều hành/JVM tạm dừng hoặc tiếp tục thread | RUNNABLE, BLOCKED, WAITING hoặc trạng thái hệ điều hành |
| Garbage collection | Thu hồi hoặc di chuyển object theo collector | GC events, pause và thay đổi heap |

Deoptimization không phải một Java exception và không có nghĩa thread đã kết thúc. Thread tiếp tục thực thi sau khi JVM khôi phục trạng thái cần thiết.

## 12. Quy trình điều tra deoptimization lặp lại

Khi nghi ngờ deoptimization gây biến động hiệu năng, hãy thực hiện:

1. **Ghi nhận runtime:** JDK version, JVM vendor, kiến trúc, collector, tiered compilation và các cờ compiler.
2. **Tái hiện workload:** dùng cùng dữ liệu, phân bố kiểu receiver, số request và nhịp tải với môi trường gặp vấn đề.
3. **Thu thập compilation evidence:** bật PrintCompilation hoặc LogCompilation trong một lần chạy có kiểm soát.
4. **Ghi JFR:** thu compilation, deoptimization và các sự kiện CPU/thread/GC cần thiết nếu runtime hỗ trợ.
5. **Nhóm theo phương thức và reason:** tìm phương thức có trap lặp lại, kiểu receiver thay đổi hoặc dependency bị invalidated.
6. **Kiểm tra code path:** xác định call site nào trở nên polymorphic, nhánh nào hiếm gặp hoặc lớp nào được nạp muộn.
7. **Đối chiếu latency:** xem sự kiện có trùng với spike latency hoặc throughput giảm hay không.
8. **Kiểm tra recompilation:** xác định profile có ổn định sau thay đổi hay phương thức liên tục bị deopt và biên dịch lại.
9. **Thay đổi từng yếu tố:** nếu cần, điều chỉnh thiết kế call site, class loading hoặc workload; đo lại trước khi thay đổi cờ JVM.

Không nên tắt JIT chỉ vì thấy deoptimization. Deoptimization là một phần của cơ chế bảo đảm tính đúng đắn. Tắt JIT có thể làm thay đổi toàn bộ hiệu năng và che khuất vấn đề thật.

## 13. Cách giảm deoptimization không cần thiết

Không phải lúc nào cũng nên cố giảm số lần deoptimization. Một số deopt là cần thiết khi workload thay đổi và là dấu hiệu JVM đang bảo toàn ngữ nghĩa. Chỉ tối ưu khi có bằng chứng chúng gây chi phí đáng kể.

Một số hướng xem xét:

- **Giữ call site ổn định khi hợp lý:** tránh thiết kế một điểm gọi có quá nhiều implementation không cần thiết nếu điều đó gây polymorphism và ảnh hưởng đường nóng.
- **Tránh profile warmup sai lệch:** warmup bằng một kiểu dữ liệu duy nhất rồi production dùng nhiều kiểu có thể tạo giả định không đại diện.
- **Nạp plugin có kế hoạch:** class loading động có thể làm thay đổi giả định CHA. Nếu hệ thống có plugin, hãy đo JIT sau giai đoạn nạp plugin thực tế.
- **Tách đường nóng và đường hiếm khi phù hợp:** cấu trúc mã có thể giúp compiler tối ưu trường hợp phổ biến mà vẫn giữ nhánh hiếm rõ ràng.
- **Không ép inline hoặc tier bằng cờ khi chưa có bằng chứng:** compiler policy có nhiều yếu tố; ép một quyết định có thể làm tăng code size hoặc giảm chất lượng tối ưu.
- **Đo lại sau mỗi thay đổi:** deoptimization count riêng lẻ không phải mục tiêu tối ưu độc lập; hãy xem latency, throughput, CPU và allocation.

## 14. Những nhầm lẫn thường gặp

1. **“Deoptimization là JVM chạy lại phương thức từ đầu.”** Không đúng. JVM khôi phục trạng thái tại một BCI thích hợp và tiếp tục theo ngữ nghĩa chương trình.
2. **“Deoptimization là Java exception.”** Không đúng. Đây là cơ chế nội bộ của runtime, không phải exception ứng dụng thông thường.
3. **“JIT chỉ có thể tối ưu nếu giả định luôn đúng.”** Không đúng. JIT có thể dùng guard/dependency và deoptimization để xử lý khi giả định bị phá vỡ.
4. **“Một lần deoptimization luôn là lỗi hiệu năng.”** Không đúng. Deoptimization là cơ chế bình thường; cần đo tần suất và tác động.
5. **“made not entrant nghĩa là phương thức Java bị xóa.”** Không đúng. Chỉ phiên bản mã máy cụ thể không còn được dùng cho lời gọi mới.
6. **“Object đã bị scalar replacement thì không thể xuất hiện lại.”** Không đúng. JVM có thể materialize object khi cần khôi phục trạng thái bytecode.
7. **“Inlining làm mất hoàn toàn frame của phương thức nguồn.”** Không đúng. Metadata có thể cho phép JVM tái tạo các frame logic đã inline.
8. **“Mọi class loading đều deoptimize toàn bộ ứng dụng.”** Không đúng. Chỉ những mã phụ thuộc vào giả định bị ảnh hưởng mới cần được xử lý.
9. **“OSR và deoptimization là cùng một việc.”** Không đúng. OSR chuyển thực thi vào mã biên dịch tại điểm trong phương thức; deoptimization chuyển ra khỏi mã tối ưu về trạng thái tổng quát.
10. **“Thấy uncommon trap trong log là chắc chắn có bug.”** Không đúng. Trap có thể là đường xử lý dự kiến cho nhánh hiếm hoặc giả định tối ưu không còn đúng.

## 15. Checklist khi phân tích một lần deoptimization

Khi ghi nhận một sự kiện, nên lưu:

- JDK, JVM implementation và phiên bản đầy đủ.
- Tên phương thức, class loader và compile ID nếu có.
- Tier và loại compilation (entry hoặc OSR).
- Reason/action của uncommon trap hoặc deoptimization nếu log cung cấp.
- Kiểu receiver hoặc class hierarchy tại thời điểm xảy ra.
- Mã có bị made not entrant hay không.
- Có compilation mới sau đó hay không.
- Latency, CPU, GC và workload tại cùng thời điểm.
- Nguồn dữ liệu: PrintCompilation, LogCompilation hay JFR.

Một báo cáo có đủ ngữ cảnh sẽ giúp phân biệt deoptimization bình thường trong warmup với tình trạng profile dao động liên tục trên đường code quan trọng.

## Kết luận

Deoptimization cho phép JVM rời khỏi mã máy được tối ưu theo giả định khi runtime thay đổi, đồng thời tiếp tục chương trình với trạng thái logic đúng. JIT dùng metadata gắn với mã biên dịch để khôi phục BCI, biến cục bộ, operand stack, frame đã inline, object bị scalar replacement và trạng thái đồng bộ hóa cần thiết. JVM sau đó tiếp tục bằng interpreter hoặc đường thực thi tổng quát hơn, cập nhật profile và có thể biên dịch lại.

Deoptimization, uncommon trap, invalidation và recompilation là các khái niệm liên quan nhưng khác nhau. Khi điều tra, hãy ghép log compilation, reason/action, JFR và dữ liệu hiệu năng theo thời gian. Đừng cố loại bỏ mọi deoptimization; hãy xác định những sự kiện nào thực sự làm tăng latency hoặc giảm throughput, sau đó thay đổi workload hay cấu trúc mã dựa trên bằng chứng. Đây là cách hiểu đúng vai trò của deoptimization trong quá trình JVM tối ưu và hoàn nguyên để tiếp tục thực thi.
