# Ảnh hưởng của inlining và deoptimization đến việc quan sát stack

## 1. Vì sao stack Java không luôn giống stack máy?

Khi đọc stack trace, thread dump hoặc bản ghi Java Flight Recorder (JFR), ta thường hình dung mỗi dòng stack tương ứng với một method đang gọi method tiếp theo. Đó là mô hình dễ hiểu ở mức mã nguồn, nhưng không nhất thiết phản ánh chính xác cách JVM đang thực thi mã tại thời điểm quan sát.

JVM có thể diễn giải bytecode, biên dịch method thành mã máy bằng Just-In-Time compiler (JIT), rồi tối ưu mã máy. Một tối ưu quan trọng là **inlining**: thay lời gọi method bằng phần thân method được gọi ngay trong mã máy của caller. Khi đó, một method vẫn tồn tại trong luồng thực thi logic nhưng không còn một physical stack frame riêng.

Nếu một giả định mà JIT dựa vào không còn đúng, JVM có thể thực hiện **deoptimization**: rời mã máy đã tối ưu và khôi phục trạng thái thực thi ở mức interpreter hoặc một dạng mã ít tối ưu hơn. Quá trình này có thể dựng lại các logical frame đã bị gộp bởi inlining.

Vì vậy, khi quan sát stack cần phân biệt:

- **Logical stack:** chuỗi lời gọi method theo ngữ nghĩa chương trình Java.
- **Physical stack:** các frame và vùng lưu trạng thái thực sự được runtime sử dụng ở thời điểm đó.
- **Native stack:** stack ở tầng mã máy, thư viện native, JVM và hệ điều hành.
- **Stack trace Java:** biểu diễn stack mà JVM cung cấp cho công cụ Java; nó có thể tái tạo logical frame chứ không chỉ liệt kê physical frame.

Một method bị inline không có nghĩa là method đó “không chạy”. Nó chỉ có nghĩa JIT đã tối ưu cách thực hiện lời gọi, còn JVM phải giữ đủ thông tin để duy trì hành vi Java có thể quan sát được.

## 2. Inlining là gì?

### 2.1. Tối ưu lời gọi method

Xét ví dụ:

```java
public final class PriceService {
    public int finalPrice(int base, int discount) {
        return applyDiscount(base, discount);
    }

    private int applyDiscount(int base, int discount) {
        return base - normalizeDiscount(discount);
    }

    private int normalizeDiscount(int discount) {
        if (discount < 0) {
            return 0;
        }
        return Math.min(discount, 100);
    }
}
```

Ở mức bytecode, `finalPrice` gọi `applyDiscount`, rồi `applyDiscount` gọi `normalizeDiscount`. Nếu các method này đủ nhỏ và được gọi thường xuyên, JIT có thể inline chúng.

Mã máy được tạo có thể gần với ý tưởng sau:

```java
public int finalPrice(int base, int discount) {
    int normalized;
    if (discount < 0) {
        normalized = 0;
    } else {
        normalized = Math.min(discount, 100);
    }
    return base - normalized;
}
```

Đây là minh họa ở mức logic, không phải mã máy thực tế mà JIT bắt buộc phải sinh. Sau inlining, compiler có thể tiếp tục loại bỏ nhánh, constant folding, common subexpression hoặc các tối ưu khác dựa trên thông tin kiểu và profile runtime.

Inlining thường giúp:

- Loại bỏ chi phí gọi method và quản lý frame riêng.
- Tạo cơ hội tối ưu liên tục qua nhiều method.
- Cho compiler thấy giá trị hằng, kiểu đối tượng và nhánh điều kiện ở phạm vi rộng hơn.
- Giảm overhead trong các method nhỏ được gọi rất thường xuyên.

Tuy nhiên, inline quá nhiều có thể làm tăng kích thước mã máy, áp lực instruction cache và chi phí biên dịch. JIT phải cân bằng lợi ích của việc mở rộng method với chi phí code size và chất lượng tối ưu.

### 2.2. JIT quyết định inline như thế nào?

Inlining là quyết định tối ưu động, phụ thuộc implementation và dữ liệu quan sát khi chương trình chạy. HotSpot có thể cân nhắc:

- Method có đủ nóng (hot) hay không.
- Kích thước bytecode và độ phức tạp của method.
- Kiểu receiver tại điểm gọi là đơn hình (monomorphic), đa hình hay rất đa hình.
- Profile về kiểu đối tượng, nhánh và tần suất gọi.
- Giới hạn kích thước inline và ngân sách compiler.
- Các giả định về class hierarchy và khả năng method bị override.

Không có quy tắc rằng mọi method nhỏ đều chắc chắn được inline, hoặc mọi method lớn đều không bao giờ được inline. Kết quả có thể thay đổi theo JDK, phiên bản compiler, cấu hình JVM, dữ liệu đầu vào và lịch sử chạy của ứng dụng.

Một method được inline ở một call site không có nghĩa tất cả call site của method đó đều được inline. Cùng một method có thể được inline ở một caller và được gọi thông thường ở caller khác.

### 2.3. Inlining không thay đổi ngữ nghĩa Java

JIT phải giữ hành vi chương trình theo hợp đồng của Java. Nếu method được inline ném exception, trả kết quả hoặc thực hiện side effect, những hành vi đó vẫn phải được bảo toàn.

Điều cần phân biệt là **hình dạng thực thi vật lý** có thể khác, trong khi **chuỗi lời gọi logic** vẫn có thể được JVM tái tạo cho stack walking, exception và công cụ chẩn đoán.

## 3. Logical frame và physical frame khi method được inline

### 3.1. Trước và sau inlining

Giả sử chuỗi lời gọi là:

```text
CheckoutController.handle()
  -> CheckoutService.checkout()
      -> PriceService.finalPrice()
          -> PriceService.normalizeDiscount()
```

Nếu tất cả method đều được thực thi bằng interpreter hoặc được biên dịch nhưng không inline, mỗi method có thể tương ứng với một frame logic riêng trên stack.

Sau khi JIT inline `finalPrice` và `normalizeDiscount` vào caller, mã máy có thể chỉ có một compiled frame vật lý chứa phần việc của nhiều method. JVM lưu metadata để biết những method logic nào đang được biểu diễn trong frame đó.

```mermaid
flowchart TB
    subgraph A["Trước inlining: các frame riêng"]
      A1["CheckoutController.handle"]
      A2["CheckoutService.checkout"]
      A3["PriceService.finalPrice"]
      A4["PriceService.normalizeDiscount"]
      A1 --> A2 --> A3 --> A4
    end
    subgraph B["Sau inlining: một compiled frame có nhiều logical scope"]
      B1["Compiled frame của checkout"]
      B2["Logical scope: finalPrice"]
      B3["Logical scope: normalizeDiscount"]
      B1 --> B2 --> B3
    end
    A -. "JIT inline" .-> B
```

Sơ đồ chỉ minh họa quan hệ logic. Một compiled frame thực tế có thể chứa nhiều vùng mã, register, spill slot và metadata phức tạp hơn; không phải lúc nào toàn bộ chuỗi method cũng được gộp thành một frame.

### 3.2. JVM giữ thông tin gì để dựng lại stack?

Compiler cần lưu metadata ánh xạ mã máy về bytecode và trạng thái Java tương ứng. Trong HotSpot, thông tin dạng scope/debug metadata mô tả những điều như:

- Method Java nào đang được thực thi.
- Bytecode index (BCI) tương ứng với vị trí mã máy.
- Chuỗi method logic đã được inline vào compiled method.
- Vị trí các local variable và operand stack value trong register hoặc stack slot.
- Trạng thái monitor/synchronization cần thiết.
- Thông tin về đối tượng ảo (virtual object) có thể chưa được cấp phát thành object vật lý.

Khi stack walker cần hiển thị stack, JVM có thể dùng metadata này để biểu diễn các method đã inline như logical frame. Vì vậy, stack trace Java trong HotSpot thường vẫn có thể hiển thị method đã inline dù không có physical frame riêng cho method đó.

Không nên hiểu metadata này như một bản sao nguyên vẹn của stack trước tối ưu. JIT có thể loại bỏ biến không còn cần thiết, giữ giá trị trong register, hợp nhất nhánh hoặc loại bỏ object. Metadata lưu đủ trạng thái cần cho các điểm quan sát và deoptimization mà implementation hỗ trợ.

### 3.3. Stack trace không phải bản đồ physical stack

`Throwable.getStackTrace()` trả về các `StackTraceElement` mô tả stack tại thời điểm throwable được tạo hoặc được fill lại. Đây là biểu diễn logic do JVM cung cấp.

Một số điểm quan trọng:

- Stack trace có thể chứa method đã inline.
- Một số frame có thể bị ẩn hoặc được lọc theo API/framework.
- Reflection, lambda, proxy, generated code và native method có thể làm stack trông khác mã nguồn.
- JVM có thể không cung cấp mọi frame trong mọi tình huống; API không nên được dùng như một hợp đồng về số lượng frame vật lý.
- Tên file và số dòng phụ thuộc metadata debug/source được biên dịch vào class file và khả năng ánh xạ của runtime.

Ví dụ:

```java
public final class StackTraceDemo {
    static void outer(boolean fail) {
        middle(fail);
    }

    static void middle(boolean fail) {
        inner(fail);
    }

    static void inner(boolean fail) {
        if (fail) {
            throw new IllegalStateException("diagnostic");
        }
    }

    public static void main(String[] args) {
        for (int i = 0; i < 100_000; i++) {
            outer(false);
        }
        try {
            outer(true);
        } catch (IllegalStateException e) {
            e.printStackTrace();
        }
    }
}
```

Vòng lặp tạo profile để các method có cơ hội trở nên nóng; sau đó nhánh lỗi được thực hiện một lần để in trace. JIT có thể tối ưu một số method trong chuỗi lời gọi, nhưng ví dụ không bảo đảm một quyết định inline hoặc deoptimization cụ thể. Khi exception được tạo, stack trace thường vẫn mô tả chuỗi lời gọi logic. Việc method có được inline hay không không nên làm thay đổi kết quả nghiệp vụ của chương trình.

## 4. Deoptimization là gì?

### 4.1. Rời mã máy đã tối ưu để khôi phục trạng thái Java

JIT tối ưu dựa trên profile và một số giả định. Khi giả định không còn đúng, tiếp tục chạy mã máy đã tối ưu có thể không còn an toàn hoặc không còn tối ưu. JVM có thể deoptimize compiled code hoặc một phần activation đang chạy.

Deoptimization thường gồm các ý tưởng:

1. Xác định điểm trong compiled code mà runtime có thể chuyển trạng thái.
2. Đọc metadata để biết logical method, BCI và trạng thái từng frame.
3. Khôi phục các interpreter frame hoặc trạng thái thực thi tương đương.
4. Tái tạo local variable, operand stack, monitor và object cần thiết.
5. Tiếp tục thực thi theo đường đi phù hợp, có thể quay lại interpreter hoặc một phiên bản compiled code khác sau này.

Deoptimization là một kỹ thuật runtime bình thường, không mặc định là lỗi ứng dụng hay crash JVM. Nó có thể làm tăng chi phí trong một giai đoạn vì phải khôi phục frame và sau đó có thể biên dịch lại.

### 4.2. Vì sao deoptimization xảy ra?

Một số nguyên nhân phổ biến trong HotSpot:

- **Speculative assumption bị vô hiệu:** compiler tối ưu dựa trên một kiểu receiver hoặc class hierarchy được quan sát trước đó, nhưng runtime xuất hiện kiểu mới làm giả định không còn đúng.
- **Uncommon trap:** một nhánh hiếm hoặc tình huống ít gặp xuất hiện tại điểm mà compiler đã tối ưu theo giả định nhánh đó không xảy ra thường xuyên.
- **Class loading hoặc class hierarchy thay đổi:** một class mới được nạp có thể làm mất hiệu lực giả định về dispatch hoặc method implementation.
- **Kiểm tra runtime không còn thỏa:** một điều kiện mà mã tối ưu dựa vào bị vi phạm, khiến runtime phải quay về trạng thái Java tổng quát hơn.
- **Yêu cầu của công cụ hoặc runtime:** một số thao tác debug, profiling hoặc cơ chế runtime có thể yêu cầu trạng thái frame dễ quan sát hơn. Việc đi qua safepoint tự nó không có nghĩa là method đã bị deoptimize.

Không phải mọi exception đều gây deoptimization. Một exception Java thông thường có thể được xử lý ngay trong compiled code nếu compiler đã tạo đường xử lý phù hợp. Deoptimization xảy ra khi runtime cần khôi phục trạng thái hoặc rời compiled path theo cơ chế của implementation.

### 4.3. Ví dụ về giả định kiểu bị thay đổi

Giả sử một method nhận interface:

```java
interface Formatter {
    String format(String value);
}

final class PlainFormatter implements Formatter {
    public String format(String value) {
        return value.trim();
    }
}

final class LocalizedFormatter implements Formatter {
    public String format(String value) {
        return "[" + value.trim() + "]";
    }
}

public final class FormatService {
    public String render(Formatter formatter, String value) {
        return formatter.format(value);
    }
}
```

Nếu một call site ban đầu hầu như chỉ nhận `PlainFormatter`, JIT có thể tối ưu dựa trên profile đó, có thể inline implementation được quan sát kèm guard phù hợp.

Sau này, `LocalizedFormatter` xuất hiện tại cùng call site. Nếu guard không còn đúng, runtime có thể đi qua uncommon trap/deoptimization hoặc đường dispatch tổng quát tùy code đã sinh. JVM vẫn phải gọi đúng implementation theo ngữ nghĩa dynamic dispatch.

Đây là ví dụ khái niệm. Không thể suy ra chỉ từ mã nguồn rằng HotSpot chắc chắn inline method này hoặc chắc chắn deopt khi gặp kiểu thứ hai; cần quan sát compiler log/JFR trên đúng runtime và workload.

### 4.4. Deoptimization và materialization của object ảo

Một tối ưu khác thường đi cùng inlining là escape analysis và scalar replacement. Nếu JIT chứng minh object không thoát khỏi phạm vi cần thiết, nó có thể không cấp phát object theo cách thông thường mà biểu diễn các field như các giá trị riêng lẻ trong register/stack slot.

Ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Nếu object `Point` không thoát ra ngoài và compiler tối ưu được, object có thể được scalar-replace thay vì tồn tại như một allocation thông thường. Nếu sau đó cần deoptimization tại điểm mà object logic vẫn phải được quan sát, JVM có thể **materialize** object: tạo object thật và khôi phục field từ các giá trị đã được lưu.

Điều này giúp giải thích vì sao debugger hoặc heap observation có thể cho thấy trạng thái khác nhau trước và sau một deoptimization. Không phải mọi object trong source đều tương ứng với một object heap ở mọi thời điểm thực thi.

## 5. Inlining và deoptimization ảnh hưởng đến stack trace ra sao?

### 5.1. Stack trace khi exception được ném từ method đã inline

Giả sử `outer()` gọi `middle()`, `middle()` gọi `inner()`, và JIT inline cả hai method con vào `outer()`. Khi `inner()` ném exception:

- Về vật lý, CPU có thể đang thực thi mã trong một compiled frame của `outer`.
- Về logic, exception phát sinh trong `inner`.
- JVM dùng metadata của compiled code để xác định logical method và BCI tương ứng.
- Stack trace Java có thể hiển thị `inner`, `middle`, `outer` theo chuỗi gọi logic.

Đây là một ví dụ điển hình cho việc stack trace không nhất thiết phản ánh physical frame. Khi phân tích, cần đọc stack như call path logic được runtime tái tạo, không phải danh sách frame native đang nằm trên CPU stack.

### 5.2. Stack trace sau deoptimization

Khi deoptimization xảy ra, JVM có thể khôi phục interpreter frame cho các method logic từng bị inline. Sau khi khôi phục, stack walker có thể đi qua các frame đó như những frame thực thi Java bình thường.

Điều này không có nghĩa stack trace trước và sau deoptimization bắt buộc giống nhau từng ký tự. Thời điểm chụp, vị trí ném exception, frame đã return, frame ẩn, compiler metadata và implementation đều ảnh hưởng kết quả quan sát.

Ví dụ:

- Một stack trace được tạo trước khi deoptimization có thể lấy thông tin từ compiled frame và inline metadata.
- Một stack trace được tạo sau deoptimization có thể đi qua interpreter frame đã được dựng lại.
- Hai trace có thể có chuỗi method logic tương tự nhưng line number, hidden frame hoặc chi tiết hiển thị khác nhau.

Không dùng số dòng stack trace như phép đo số physical frame hoặc mức độ inlining.

### 5.3. Deoptimization không đồng nghĩa “method bị gọi lại từ đầu”

Deoptimization cần khôi phục trạng thái chương trình tại một điểm tương ứng, không tùy tiện chạy lại toàn bộ method từ đầu. Nếu chạy lại từ đầu, side effect có thể bị lặp và vi phạm ngữ nghĩa Java.

JVM dùng bytecode index, local state, operand stack và metadata để tiếp tục ở vị trí logic thích hợp. Đây là một trong những lý do compiler phải tạo safepoint, uncommon trap và debug information đúng cách.

## 6. Quan sát stack bằng API Java

### 6.1. `Throwable.getStackTrace()`

Có thể đọc stack trace bằng API:

```java
static void inspectException() {
    try {
        callService();
    } catch (RuntimeException e) {
        for (StackTraceElement frame : e.getStackTrace()) {
            System.out.printf(
                "%s.%s(%s:%d)%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getFileName(),
                frame.getLineNumber()
            );
        }
    }
}
```

`Throwable` ghi lại stack khi được tạo hoặc khi `fillInStackTrace()` được gọi. Nếu giữ exception lâu rồi mới in, trace vẫn đại diện cho thời điểm capture, không nhất thiết là stack hiện tại lúc in.

Nếu muốn chụp vị trí hiện tại để chẩn đoán, có thể tạo exception mới tại vị trí cần đo hoặc dùng `StackWalker`. Không tạo exception liên tục trong đường hot path chỉ để quan sát stack vì việc capture stack có chi phí.

### 6.2. Dùng `StackWalker`

Từ Java 9, `StackWalker` cung cấp API duyệt stack hiện tại theo cách có kiểm soát:

```java
import java.lang.StackWalker;

public final class StackInspector {
    private static final StackWalker WALKER =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

    public static void printCurrentStack() {
        WALKER.forEach(frame -> {
            System.out.printf(
                "%s.%s:%d%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getLineNumber()
            );
        });
    }
}
```

`StackWalker` hữu ích khi cần:

- Lọc frame theo class hoặc package.
- Xác định caller.
- Giữ `Class` reference bằng `RETAIN_CLASS_REFERENCE`.
- Chọn cách hiển thị reflection/hidden frame thông qua các option tương ứng.

Các option thường gặp:

| Option | Tác dụng |
|---|---|
| Mặc định | Ẩn một số frame reflection và hidden frame theo quy tắc API |
| `SHOW_REFLECT_FRAMES` | Hiển thị frame reflection |
| `SHOW_HIDDEN_FRAMES` | Hiển thị hidden frame |
| `RETAIN_CLASS_REFERENCE` | Cho phép truy cập `Class` của frame |

StackWalker cho biết stack Java mà runtime cung cấp, không phải native stack đầy đủ. Kết quả vẫn chịu giới hạn của runtime và không nên dùng để suy ra physical frame count.

### 6.3. Stack trace của exception và stack hiện tại là hai thời điểm khác nhau

Đây là khác biệt quan trọng:

```java
RuntimeException failure = createFailure();

// Có thể đã qua nhiều method khác kể từ lúc exception được tạo.
printCurrentStack();

// Trace bên trong failure vẫn là nơi exception được tạo.
failure.printStackTrace();
```

`StackWalker` duyệt stack của thread hiện tại khi gọi. `Throwable.getStackTrace()` đọc trace đã được capture trong throwable. Khi phân tích lỗi bất đồng bộ hoặc exception được truyền qua nhiều tầng, cần biết trace được tạo ở thời điểm nào.

## 7. Thread dump, debugger và JFR

### 7.1. Thread dump biểu diễn logical Java frames

Có thể lấy thread dump của process đang chạy:

```bash
jcmd <pid> Thread.print -l
```

Thread dump thường hiển thị stack Java của từng thread, trạng thái thread, monitor/lock và một số thông tin native tùy runtime. Với compiled code, JVM có thể dùng metadata để hiển thị method đã inline trong stack Java.

Không nên đọc số dòng thread dump như số physical frame. Một method inline có thể vẫn xuất hiện như frame logic; ngược lại, một số frame nội bộ hoặc hidden frame có thể bị ẩn/lược bỏ.

Nếu một thread đang chạy nhanh qua method, thread dump chỉ là snapshot. Không thấy method trong một lần dump không chứng minh method chưa từng chạy. Có thể lấy nhiều dump theo thời gian nếu cần tìm lock contention, deadlock hoặc thread bị kẹt.

### 7.2. Debugger và local variable

Khi debug một method đã được JIT tối ưu:

- Local variable có thể nằm trong register hoặc bị loại bỏ nếu không còn cần thiết.
- Một biến source-level có thể không có vị trí vật lý độc lập.
- Method đã inline có thể được debugger trình bày theo logical scope nếu runtime và debug metadata hỗ trợ.
- Breakpoint hoặc thao tác inspect có thể làm runtime deoptimize một số compiled frame để cung cấp trạng thái dễ quan sát hơn.

Nếu debugger báo biến “not available” hoặc hiển thị optimized out, điều đó không nhất thiết là lỗi logic. Có thể compiler đã loại bỏ biến hoặc không còn giữ giá trị ở dạng mà debugger có thể truy xuất tại điểm dừng.

Để debug chính xác, biên dịch với debug information phù hợp và thử tái hiện ở cấu hình runtime gần với môi trường lỗi. Chạy ở interpreter mode có thể giúp so sánh nhưng làm thay đổi timing và hành vi hiệu năng.

### 7.3. JFR và sự kiện compiler

JFR có thể giúp liên hệ thời điểm compiler biên dịch, inlining và deoptimization với hành vi runtime. Tùy phiên bản JDK, nhà cung cấp và cấu hình recording, có thể có các sự kiện như:

- `jdk.Compilation`: thông tin về hoạt động biên dịch method.
- `jdk.CompilerInlining`: quyết định hoặc thông tin inlining của compiler, nếu runtime phát hành sự kiện này.
- `jdk.Deoptimization`: thông tin về deoptimization, nếu sự kiện được cung cấp và bật.
- `jdk.ExecutionSample`: mẫu stack của thread đang thực thi.
- Các sự kiện thread, allocation, monitor contention và GC để đặt compiler behavior vào bối cảnh tải ứng dụng.

Tên, trường dữ liệu, ngưỡng và trạng thái mặc định của sự kiện có thể thay đổi giữa các bản JDK. Hãy kiểm tra metadata của recording và event settings thay vì giả định mọi JDK đều phát cùng một tập sự kiện.

Bắt đầu recording trên process đang chạy:

```bash
jcmd <pid> JFR.start name=execution settings=profile filename=execution.jfr
```

Xuất recording:

```bash
jcmd <pid> JFR.dump name=execution filename=execution-dump.jfr
```

Dừng recording:

```bash
jcmd <pid> JFR.stop name=execution
```

Có thể xem sự kiện bằng Java Mission Control hoặc công cụ `jfr` đi kèm JDK:

```bash
jfr summary execution-dump.jfr
jfr print --events jdk.Compilation,jdk.ExecutionSample execution-dump.jfr
```

Cú pháp và sự kiện có thể khác giữa các bản JDK. Khi cần điều tra deoptimization cụ thể, kiểm tra `jfr metadata` hoặc danh sách event của runtime để xác nhận tên event hiện có.

## 8. Quan sát quyết định inlining trong HotSpot

### 8.1. Bật compiler log chẩn đoán

HotSpot có các diagnostic flag để in quyết định biên dịch và inlining:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

- `UnlockDiagnosticVMOptions` mở nhóm tùy chọn chẩn đoán.
- `PrintCompilation` in thông tin method được biên dịch.
- `PrintInlining` in quyết định inline và lý do compiler chấp nhận/từ chối tại call site.

Đây là tùy chọn riêng của HotSpot, không phải cờ chuẩn cho mọi JVM. Output có thể rất lớn và làm thay đổi timing; chỉ bật trong lần chạy chẩn đoán có kiểm soát.

Một dòng inlining có thể cho biết method được inline hoặc bị từ chối vì kích thước, profile hoặc một giới hạn compiler. Cần đọc cả ngữ cảnh caller và call site, không chỉ tìm tên method.

### 8.2. So sánh interpreter với JIT

Có thể chạy một workload nhỏ ở interpreter mode để so sánh:

```bash
java -Xint -jar app.jar
```

`-Xint` yêu cầu JVM chạy bytecode bằng interpreter, tắt biên dịch JIT trong cách chạy đó. Đây là chế độ chẩn đoán, thường chậm hơn đáng kể và làm thay đổi timing, allocation behavior quan sát được, scheduling cũng như profile runtime.

Nếu stack trace khác nhau giữa `-Xint` và chế độ JIT mặc định, hãy kiểm tra:

- Method nào đã được biên dịch/inlined.
- Có deoptimization hoặc uncommon trap không.
- Có frame reflection/hidden/native nào bị lọc không.
- Stack trace được capture ở cùng vị trí và cùng thời điểm chưa.
- Có fast-throw optimization hoặc cơ chế framework làm thay đổi trace không.

Không dùng `-Xint` làm bằng chứng rằng một lỗi chỉ tồn tại trong JIT nếu chưa kiểm tra các khác biệt timing và concurrency.

### 8.3. Fast-throw và stack trace bị lược bỏ

HotSpot có tối ưu fast-throw cho một số implicit exception lặp lại trong tình huống nhất định. Stack trace của exception có thể bị lược bỏ hoặc không được capture như lần đầu. Đây là cơ chế khác với inlining/deoptimization.

Khi điều tra trường hợp exception lặp lại mà stack trace thiếu thông tin, có thể thử chẩn đoán bằng:

```bash
java -XX:-OmitStackTraceInFastThrow -jar app.jar
```

Cờ này là tùy chọn HotSpot và không phải giải pháp mặc định cho production. Cần xác định đúng exception và runtime trước khi thay đổi cấu hình.

## 9. Những yếu tố khác làm stack trace thay đổi

Inlining và deoptimization chỉ là hai yếu tố. Khi so sánh stack trace giữa các môi trường, hãy kiểm tra thêm:

| Yếu tố | Ảnh hưởng có thể thấy |
|---|---|
| Reflection | Có thể có hoặc bị ẩn các frame reflection tùy API và cách stack được lấy |
| Lambda và generated code | Tên method/class có thể là dạng synthetic hoặc hidden |
| Proxy/framework | Thêm frame trung gian hoặc wrapper |
| Native method/JNI | Có thể xuất hiện frame native hoặc ranh giới Java/native |
| Exception được tạo ở nơi khác | Trace phản ánh nơi capture, không phải nơi in |
| Fast-throw | Một số implicit exception lặp lại có thể thiếu stack trace đầy đủ trên HotSpot |
| Thiếu debug metadata | File name/line number có thể không có hoặc là giá trị không xác định |
| JIT và deoptimization | Physical layout thay đổi; runtime dựng logical frame theo metadata |

Đặc biệt, không nên so sánh stack trace bằng cách đếm dòng rồi kết luận một method có hoặc không được inline. Inlining là tối ưu mã máy; stack trace là sản phẩm stack walking với metadata và quy tắc hiển thị riêng.

## 10. Quy trình điều tra khi stack trace khác giữa hai môi trường

Khi cùng một lỗi cho stack trace khác nhau trên máy phát triển và production, có thể làm theo quy trình:

1. **Chuẩn hóa điểm capture:** xác nhận exception được tạo ở cùng method và stack được chụp ở cùng thời điểm.
2. **Ghi nhận runtime:** thu thập phiên bản JDK, vendor, VM name, OS/architecture và JVM flags.
3. **Kiểm tra artifact:** bảo đảm cùng bytecode, debug metadata và dependency.
4. **Kiểm tra frame logic:** dùng `Throwable.getStackTrace()` hoặc `StackWalker` để xem các logical frame.
5. **Kiểm tra JIT:** với HotSpot, bật `PrintCompilation` và `PrintInlining` trong một lần tái hiện có kiểm soát.
6. **Kiểm tra deoptimization:** dùng JFR và compiler diagnostics nếu runtime có cung cấp sự kiện tương ứng.
7. **Loại trừ fast-throw:** xem exception có thuộc loại implicit exception lặp lại hay không; thử `-XX:-OmitStackTraceInFastThrow` trong môi trường chẩn đoán nếu phù hợp.
8. **Đối chiếu thread dump:** nếu lỗi liên quan thread hoặc lock, lấy nhiều snapshot để biết method nào đang hoạt động và thread có bị block không.
9. **So sánh chế độ interpreter:** chỉ dùng `-Xint` như một phép thử đối chiếu, không coi đó là bằng chứng duy nhất về nguyên nhân.
10. **Ghi lại giới hạn:** phân biệt điều gì được xác nhận từ log với điều gì chỉ là giả thuyết về compiler/runtime.

Một báo cáo điều tra tốt nên ghi rõ: runtime và flags, thời điểm capture, stack trace logic, compiler log, JFR recording, thread dump nếu có, cùng kết luận về mức độ chắc chắn của giả thuyết inlining/deoptimization.

## 11. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Method xuất hiện trong stack trace nghĩa là có physical frame riêng | Method có thể đã inline và được tái tạo thành logical frame. |
| Không thấy method trong thread dump nghĩa là method chưa chạy | Dump chỉ là snapshot; frame có thể đã return, bị ẩn hoặc không được biểu diễn. |
| Inlining làm thay đổi kết quả chương trình | JIT phải giữ ngữ nghĩa Java, dù physical layout khác đi. |
| Mọi exception đều gây deoptimization | Exception có thể được xử lý ngay trong compiled code; deoptimization chỉ xảy ra khi runtime cần chuyển trạng thái. |
| Deoptimization chạy lại method từ đầu | Runtime khôi phục trạng thái tại điểm tương ứng để tiếp tục, tránh lặp side effect. |
| Deoptimization là lỗi JVM | Đây là cơ chế runtime bình thường để rời mã đã tối ưu khi cần. |
| Stack trace là bản sao native stack | Stack trace Java là biểu diễn logical stack do runtime cung cấp. |
| Số dòng stack trace đo được mức độ inline | Số dòng phụ thuộc stack walking, hidden frame, metadata và thời điểm capture. |
| `-Xint` giống hệt chương trình production nhưng không có JIT | Interpreter mode làm thay đổi timing và nhiều đặc tính runtime, nên chỉ dùng để đối chiếu. |

## 12. Ghi nhớ

Inlining giúp JIT giảm chi phí gọi method và mở rộng phạm vi tối ưu. Một compiled frame vật lý có thể biểu diễn nhiều logical method frame. JVM lưu metadata để ánh xạ mã máy về method, bytecode index và trạng thái Java, nhờ đó stack trace, thread dump và debugger có thể tái tạo một phần call path logic.

Deoptimization xảy ra khi runtime cần rời mã máy đã tối ưu hoặc khôi phục trạng thái tổng quát hơn. JVM có thể dựng lại interpreter frame, local state, monitor và materialize object từng được tối ưu khỏi heap. Đây là cơ chế bình thường của execution engine, không phải bằng chứng trực tiếp của lỗi.

Khi điều tra stack, hãy phân biệt logical frame với physical frame, xác định thời điểm exception được capture, và đối chiếu stack trace với JIT compiler log, JFR, thread dump cùng runtime flags. Đừng suy ra quyết định inlining chỉ từ số dòng stack trace; hãy dùng metadata và công cụ chẩn đoán của đúng JVM để xác nhận.
