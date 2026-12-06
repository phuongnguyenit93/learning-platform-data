# Inlining và tác động đến chi phí gọi phương thức

Một lời gọi phương thức Java có thể cần xác định đích gọi, truyền tham số, chuyển quyền điều khiển và tiếp tục tại vị trí caller sau khi method hoàn tất. Với một method nhỏ được gọi rất thường xuyên, phần chi phí quanh lời gọi có thể đáng kể so với lượng công việc thực sự bên trong method. JIT compiler có thể dùng **method inlining** để thay lời gọi bằng phần thân method được nhúng vào mã của caller.

Inlining không chỉ giúp bỏ bớt một số thao tác call/return. Khi thân method được đưa vào cùng vùng tối ưu, compiler nhìn thấy nhiều biểu thức và điều kiện hơn, từ đó có thể constant propagation, loại bỏ nhánh, bỏ kiểm tra dư thừa, phân tích escape, loại bỏ allocation hoặc tối ưu vòng lặp. Ngược lại, inline quá nhiều có thể làm mã máy phình to, tăng chi phí biên dịch, gây áp lực instruction cache và làm hiệu năng giảm.

Trong JVM, quyết định inline thường dựa trên độ nóng của method, profile tại call site, kích thước method, kiểu receiver, mức biên dịch và ngân sách tối ưu của compiler. Bài học này giải thích cách JIT cân nhắc lợi ích và chi phí đó, cách virtual call có thể được inline bằng giả định runtime, khi nào deoptimization xảy ra và cách quan sát quyết định của HotSpot.

## 1. Method call có những chi phí nào?

### 1.1 Đường gọi thông thường

Xét hai method:

```java
final class PriceCalculator {
    int applyDiscount(int price, int discount) {
        return price - discount;
    }

    int total(int price, int discount, int shipping) {
        int discounted = applyDiscount(price, discount);
        return discounted + shipping;
    }
}
```

Ở mức bytecode, `total()` thực hiện một lệnh gọi `applyDiscount()`, nhận kết quả rồi cộng thêm phí vận chuyển. Khi method chưa được inline, JVM phải thực hiện một đường gọi phù hợp với loại invocation:

1. Chuẩn bị receiver và các argument theo calling convention của interpreter hoặc mã máy.
2. Xác định đích method theo ngữ nghĩa của opcode.
3. Chuyển điều khiển sang method được gọi.
4. Tạo hoặc thiết lập trạng thái thực thi cho lần gọi.
5. Chạy thân method và trả kết quả về caller.

Chi tiết vật lý phụ thuộc JVM, interpreter, JIT compiler và kiến trúc CPU. Không phải mọi lời gọi đều tạo một native stack frame đầy đủ hoặc có chi phí giống nhau.

### 1.2 Các thành phần chi phí

Một lời gọi method có thể bao gồm:

- **Dispatch:** xác định implementation cần chạy, đặc biệt với `invokevirtual` và `invokeinterface`.
- **Call/return control flow:** chuyển tới đích gọi và quay về caller.
- **Argument handling:** đưa receiver/tham số đến vị trí mà callee mong đợi.
- **Frame/state management:** duy trì local variables, operand stack, return address và metadata theo mô hình thực thi.
- **Optimization boundary:** compiler có thể khó nhìn xuyên qua ranh giới method nếu callee chưa được inline.

Với method lớn hoặc có I/O, truy cập database, lock contention hay allocation lớn, chi phí gọi thường nhỏ so với công việc bên trong. Với method cực nhỏ trong một loop nóng, chi phí dispatch và call/return có thể chiếm tỷ lệ đáng kể.

### 1.3 Chi phí quan trọng thường là cơ hội tối ưu bị bỏ lỡ

Ví dụ `applyDiscount()` chỉ có một phép trừ. Bản thân call/return có thể không đắt, nhưng khi method chưa inline, compiler ở caller có thể không biết `discount` là hằng số trong một call path cụ thể, hoặc không kết hợp được phép trừ với các phép toán liền kề.

Inlining mở ranh giới tối ưu: compiler có thể nhìn thấy cả caller và callee trong cùng intermediate representation (IR), rồi đơn giản hóa toàn bộ biểu thức. Lợi ích này đôi khi lớn hơn phần call overhead được loại bỏ.

## 2. Inlining là gì?

### 2.1 Khái niệm

**Method inlining** là tối ưu compiler thay một lời gọi method bằng phần thân của method được gọi tại call site. Compiler làm việc trên biểu diễn trung gian hoặc graph nội bộ, không đơn giản sao chép nguyên văn source code.

Ví dụ ban đầu:

```java
int applyDiscount(int price, int discount) {
    return price - discount;
}

int total(int price, int discount, int shipping) {
    return applyDiscount(price, discount) + shipping;
}
```

Sau khi inline về mặt khái niệm:

```java
int total(int price, int discount, int shipping) {
    return (price - discount) + shipping;
}
```

Đây là hình dung ở cấp ngôn ngữ. Mã máy cuối cùng có thể chỉ còn vài lệnh arithmetic, hoặc còn được đơn giản hóa thêm nếu compiler biết một số argument là hằng số.

### 2.2 Inlining không thay đổi ngữ nghĩa Java

Inlining phải bảo toàn kết quả quan sát được của chương trình:

- Thứ tự đánh giá biểu thức và side effect.
- Hành vi ném và bắt exception.
- Quy tắc dispatch và implementation được chọn.
- Quy tắc đồng bộ của `synchronized`.
- Hành vi kiểm tra null, cast và array bounds.
- Giá trị trả về và các hiệu ứng lên object dùng chung.

JIT có thể loại bỏ một số kiểm tra hoặc thao tác chỉ khi chứng minh chúng không cần thiết trong đường thực thi đã tối ưu. Nếu giả định dựa trên profile không còn đúng, JVM phải có đường fallback hoặc cơ chế deoptimization để giữ ngữ nghĩa.

### 2.3 Inlining khác với inline trong source hoặc macro

Java không có từ khóa `inline` để yêu cầu JVM bắt buộc inline một method. Modifier `final`, `private` hay `static` có thể giúp compiler suy luận đích gọi, nhưng không bảo đảm method chắc chắn được inline.

Quyết định inline thường là quyết định runtime của JIT dựa trên profile và heuristic. Compiler có thể không inline một method nhỏ nếu call site lạnh hoặc có lý do kỹ thuật khác; ngược lại, một method không quá nhỏ có thể được inline nếu nó nóng và đem lại lợi ích tối ưu.

## 3. Những loại invocation trong bytecode

JVM có nhiều opcode gọi method. Loại opcode ảnh hưởng đến cách xác định đích gọi và khả năng tối ưu:

| Opcode | Ngữ nghĩa khái quát | Đặc điểm cho JIT |
|---|---|---|
| `invokestatic` | Gọi static method. | Đích gọi được xác định theo method reference; không cần virtual dispatch trên receiver. |
| `invokespecial` | Gọi constructor, private method hoặc một số lời gọi special như `super`. | Ngữ nghĩa chọn method đặc biệt, thường dễ xác định đích hơn virtual call. |
| `invokevirtual` | Gọi instance method theo class runtime của receiver. | Có thể cần virtual dispatch; profile receiver giúp JIT devirtualize và inline. |
| `invokeinterface` | Gọi method qua interface. | Có thể có nhiều implementation; type profile và guard hỗ trợ inline. |
| `invokedynamic` | Gọi call site được liên kết qua bootstrap method. | Sau linkage và profiling, JIT có thể tối ưu target; hành vi phụ thuộc call site. |

JIT không nhất thiết giữ nguyên một lệnh call tương ứng cho mỗi opcode. Sau phân tích và tối ưu, call có thể biến mất do inlining, được thay bằng intrinsic, hoặc được giữ dưới dạng direct/indirect call.

## 4. Khi nào JIT cân nhắc inline?

### 4.1 Hotness của method và call site

JIT thường ưu tiên tối ưu code thực sự tiêu tốn thời gian. Các tín hiệu có thể bao gồm:

- Method được gọi thường xuyên.
- Call site nằm trong một method/loop nóng.
- Profile cho thấy một số receiver type xuất hiện thường xuyên.
- Callee nhỏ hoặc có thể tối ưu tốt sau khi inline.
- Mức biên dịch hiện tại và lượng profile đã thu thập.

Một method nhỏ chỉ được gọi một lần trong startup path thường không đáng để compiler tốn nhiều công tối ưu. Cùng method đó nếu được gọi hàng triệu lần trong request loop có thể trở thành ứng viên inline tốt.

### 4.2 Kích thước callee và ngân sách code growth

Inlining làm tăng kích thước IR và có thể làm tăng kích thước mã máy. Compiler phải cân bằng:

- Kích thước callee và số node/bytecode cần đưa vào caller.
- Độ sâu của chuỗi inline (method inline một method khác, rồi method đó inline tiếp).
- Tần suất call site.
- Số lượng call site cùng inline một callee.
- Chi phí compile và thời gian tối ưu.
- Khả năng tăng tốc dự kiến so với code growth.

Không có một ngưỡng kích thước duy nhất áp dụng cho mọi JDK và mọi tier. HotSpot có các heuristic và cờ điều khiển khác nhau theo phiên bản, tier và cấu hình.

### 4.3 Tính đơn giản của call site

Call site có một implementation rõ ràng thường dễ inline hơn call site có nhiều receiver type. Tuy nhiên, virtual call vẫn có thể được inline nếu profile đủ ổn định và compiler tạo được guard phù hợp.

### 4.4 Tiered compilation

HotSpot thường dùng tiered compilation:

| Thành phần | Vai trò liên quan đến inlining |
|---|---|
| Interpreter | Thực thi bytecode và thu thập bộ đếm/profile ban đầu. |
| C1 | Biên dịch nhanh, có thể inline các method đơn giản và thu thập profile ở một số tier. |
| C2 | Có thể dùng profile sâu hơn để inline và thực hiện các tối ưu liên phương thức mạnh hơn. |
| Code Cache | Lưu nmethod đã biên dịch cùng metadata cần thiết. |

Chi tiết tier và heuristic phụ thuộc phiên bản HotSpot, kiến trúc và flags. Không nên giả định mọi method đều phải đi qua một chuỗi C1 rồi C2 cố định trước khi được inline.

## 5. Monomorphic, polymorphic và megamorphic call site

Inlining virtual call phụ thuộc nhiều vào kiểu receiver thực tế tại call site.

### 5.1 Monomorphic call site

Một call site được gọi là **monomorphic** khi profile quan sát một receiver class chủ yếu hoặc duy nhất tại vị trí gọi đó.

```java
interface Formatter {
    String format(int value);
}

final class DecimalFormatter implements Formatter {
    public String format(int value) {
        return Integer.toString(value);
    }
}

String render(Formatter formatter, int value) {
    return formatter.format(value);
}
```

Nếu `render()` luôn nhận `DecimalFormatter` tại call site này, JIT có thể suy đoán target là `DecimalFormatter.format()`. Mã máy có thể kiểm tra class của receiver, chạy phần thân đã inline nếu guard đúng và dùng đường fallback cho trường hợp khác.

### 5.2 Polymorphic call site

Call site là polymorphic khi nhiều receiver type xuất hiện. Nếu chỉ có một số ít type thường gặp, JIT có thể inline nhiều target với các type guard:

```java
final class HexFormatter implements Formatter {
    public String format(int value) {
        return Integer.toHexString(value);
    }
}
```

Nếu call site chủ yếu nhận `DecimalFormatter` và `HexFormatter`, compiler có thể tạo một chuỗi kiểm tra kiểu:

```text
if receiver is DecimalFormatter:
    chạy phần thân DecimalFormatter.format đã inline
else if receiver is HexFormatter:
    chạy phần thân HexFormatter.format đã inline
else:
    đi vào đường gọi tổng quát
```

Đây là pseudo-code giải thích ý tưởng, không phải assembly bắt buộc. Lợi ích là loại bỏ virtual dispatch cho các target thường gặp; chi phí là thêm guard và code size.

### 5.3 Megamorphic call site

Call site trở thành megamorphic khi có nhiều receiver type khác nhau, khiến việc inline nhiều implementation không còn kinh tế hoặc profile không ổn định. JIT có thể giữ một virtual/interface call tổng quát thay vì inline.

Ví dụ framework gọi `serialize()` trên một interface chung nhưng mỗi request tạo hoặc dùng nhiều implementation serializer khác nhau. Nếu một call site thực sự quan sát rất nhiều receiver class, compiler khó tạo một chuỗi guard có lợi.

Không có một số lượng class cố định để mọi JVM phân loại monomorphic, polymorphic hay megamorphic. Ngưỡng và heuristic là chi tiết implementation; hãy xem profile và log thực tế.

### 5.4 Call site profile khác với kiểu khai báo của biến

Biến được khai báo là `Formatter` không có nghĩa call site nhất thiết megamorphic. Điều quan trọng là receiver class thực tế xuất hiện tại vị trí gọi trong workload. Ngược lại, biến khai báo bằng một class cụ thể cũng không bảo đảm inline nếu method lạnh, callee lớn hoặc compiler không có đủ ngân sách.

## 6. Devirtualization và inline cache

### 6.1 Devirtualization

**Devirtualization** là quá trình xác định hoặc thu hẹp đích của virtual call để compiler có thể xử lý nó như một direct call hoặc inline target. JIT có thể dựa vào:

- Receiver type được biết rõ từ kiểu tĩnh hoặc cấu trúc class.
- Method/class `final` hoặc method `private`.
- Hierarchy analysis cho thấy chỉ có một implementation phù hợp trong phạm vi đang biết.
- Runtime profile cho thấy call site chủ yếu nhận một hoặc vài receiver type.

Devirtualization không đồng nghĩa luôn inline. Sau khi biết target, compiler vẫn có thể giữ direct call nếu callee quá lớn, cold hoặc việc inline không có lợi.

### 6.2 Inline cache và type guard

HotSpot có thể dùng profile và inline-cache mechanisms để ghi nhận receiver type tại call site. Khi compiled code dựa trên một receiver type cụ thể, guard kiểm tra giả định đó trước khi chạy phần thân inline.

```mermaid
flowchart TD
    A[Virtual call site] --> B[Đọc receiver type/profile]
    B --> C{Target ổn định?}
    C -- Một target --> D[Devirtualize]
    D --> E[Type guard]
    E --> F[Inline target]
    C -- Vài target --> G[Polymorphic guards]
    G --> H[Inline các target thường gặp]
    C -- Nhiều target --> I[Giữ generic dispatch]
    F --> J[Fallback hoặc deopt nếu guard thất bại]
    H --> J
```

Sơ đồ thể hiện các hướng quyết định khái quát. Cấu trúc inline cache, guard và fallback cụ thể phụ thuộc compiler tier và phiên bản HotSpot.

### 6.3 Type profile thay đổi theo workload

Một call site có thể monomorphic trong giai đoạn warmup nhưng polymorphic khi lưu lượng production thay đổi. Nếu JIT đã inline dựa trên giả định receiver ổn định, runtime phải bảo đảm các receiver mới vẫn được xử lý đúng qua guard, uncommon trap, deoptimization hoặc compilation mới.

Vì vậy, benchmark chỉ dùng một implementation có thể đánh giá quá lạc quan so với production có nhiều implementation.

## 7. Inlining mở ra những tối ưu liên phương thức

Giá trị lớn của inlining thường đến từ việc compiler nhìn thấy cả caller và callee.

### 7.1 Constant propagation và constant folding

```java
static int scale(int value, int factor) {
    return value * factor;
}

int calculate() {
    return scale(10, 4);
}
```

Sau khi inline, compiler có thể thấy argument là hằng số và rút gọn biểu thức thành `40`. Nếu kết quả không cần thiết cho các side effect khác, một phần hoặc toàn bộ phép tính có thể bị loại bỏ.

### 7.2 Dead-code elimination

```java
static int choose(boolean enabled) {
    if (enabled) {
        return 100;
    }
    return 200;
}

int fixedPath() {
    return choose(true);
}
```

Inlining cho phép compiler thấy `enabled` là `true`; nhánh còn lại có thể bị loại bỏ. Nếu method không inline, compiler có thể không chứng minh được điều đó tại caller.

### 7.3 Loại bỏ kiểm tra dư thừa

Sau inlining, compiler có thể chứng minh một null check, cast check hoặc bounds check không thể thất bại trong đường thực thi cụ thể. Việc loại bỏ chỉ hợp lệ khi ngữ nghĩa exception và side effect vẫn được bảo toàn.

### 7.4 Escape analysis và scalar replacement

```java
final class Pair {
    final int left;
    final int right;

    Pair(int left, int right) {
        this.left = left;
        this.right = right;
    }
}

int sumPair(int value) {
    Pair pair = new Pair(value, value + 1);
    return pair.left + pair.right;
}
```

Nếu `Pair` không thoát khỏi method và JIT nhìn thấy đủ thân constructor cùng các lần đọc field nhờ inlining, escape analysis có thể chứng minh object không cần tồn tại như một object heap thông thường. Compiler có thể scalar-replace object bằng hai giá trị số và loại bỏ allocation.

Điều này là một tối ưu có điều kiện, không phải bảo đảm mọi object local sẽ được đặt trên stack. Nếu reference thoát ra ngoài, được lưu vào field dùng chung hoặc đi qua một đường code không phân tích được, allocation có thể vẫn còn.

### 7.5 Lock elimination và lock coarsening

Inlining có thể giúp compiler thấy phạm vi object và monitor rõ hơn. Nếu object được chứng minh không thoát khỏi thread, JIT có thể loại bỏ một số thao tác lock vì không có thread khác có thể tranh chấp monitor đó. Trong một số trường hợp, các vùng synchronized liền kề có thể được gộp lock (lock coarsening) để giảm chi phí.

Các tối ưu này phải bảo toàn ngữ nghĩa đồng bộ và chỉ được áp dụng khi compiler chứng minh điều kiện phù hợp. Inlining tự nó không xóa `synchronized` một cách tùy tiện.

### 7.6 Tối ưu vòng lặp

Nếu một method nhỏ được gọi bên trong loop, inline nó có thể giúp compiler tối ưu xuyên qua call boundary:

```java
for (int i = 0; i < values.length; i++) {
    total += normalize(values[i]);
}
```

Nếu `normalize()` được inline, JIT có thể đưa điều kiện bất biến ra ngoài loop, đơn giản hóa nhánh hoặc kết hợp phép toán với loop body. Đây là lý do một method nhỏ được gọi trong hot loop có thể là ứng viên inline quan trọng.

## 8. Lợi ích và chi phí của inlining

### 8.1 Lợi ích

- Giảm hoặc loại bỏ call/return và một phần dispatch overhead.
- Cho phép constant propagation và constant folding xuyên method.
- Tạo cơ hội dead-code elimination và loại bỏ kiểm tra dư thừa.
- Hỗ trợ escape analysis, scalar replacement và lock optimization.
- Mở cơ hội tối ưu loop body và register allocation trên vùng code lớn hơn.
- Có thể giảm nhánh gián tiếp và cải thiện khả năng dự đoán nhánh ở call site.

### 8.2 Chi phí và rủi ro

| Chi phí | Vì sao có thể xảy ra |
|---|---|
| Code bloat | Thân callee được đưa vào nhiều call site, làm code size tăng. |
| Instruction-cache pressure | Mã lớn hơn có thể làm CPU instruction cache kém hiệu quả. |
| Compile-time tăng | IR lớn hơn khiến tối ưu và register allocation tốn thời gian hơn. |
| Register pressure | Nhiều giá trị sống cùng lúc có thể làm tăng spill/reload. |
| Branch complexity | Inline nhiều target hoặc nhiều nhánh có thể làm code phức tạp. |
| Code Cache pressure | Nhiều nmethod hoặc mã máy lớn chiếm thêm Code Cache. |
| Startup/warmup cost | JIT phải thực hiện nhiều compilation hơn trước khi đạt steady state. |

Inlining không phải càng nhiều càng tốt. Một method lớn được inline vào nhiều nơi có thể làm code phình đáng kể, gây instruction-cache miss và làm throughput giảm dù số lời gọi giảm.

### 8.3 Vì sao method nhỏ thường được inline nhưng không phải luôn luôn?

Method nhỏ có chi phí code growth thấp và dễ tối ưu. Tuy nhiên, compiler còn xem xét hotness, call-site profile, compilation tier, độ sâu inline, exception path, recursion và ngân sách tối ưu. Một method nhỏ nhưng rất lạnh có thể không đáng inline; một method lớn nhưng nóng có thể được inline một phần hoặc chỉ trong một số call site.

## 9. Những trường hợp inlining bị hạn chế

JIT có thể từ chối hoặc giới hạn inline trong các tình huống:

- Callee quá lớn hoặc inline sẽ làm caller vượt ngân sách code growth.
- Call site lạnh hoặc chưa có profile đủ tin cậy.
- Virtual call có quá nhiều receiver type và không có target nổi trội.
- Method có cấu trúc đặc biệt, native boundary hoặc bytecode mà compiler không thể inline theo cách hiện tại.
- Độ sâu inline đã đạt giới hạn heuristic.
- Recursion hoặc mutual recursion khiến mở rộng code không có điểm dừng hữu ích.
- Compiler queue/CPU budget hoặc Code Cache đang chịu áp lực.
- Inlining có thể làm tăng register pressure hoặc làm xấu layout code.

Một số method native hoặc library method có thể được xử lý bằng **intrinsic**: JIT thay lời gọi bằng một chuỗi thao tác máy đặc biệt thay vì inline một thân Java thông thường. Intrinsic là cơ chế riêng; không nên coi mọi lời gọi nhanh của JDK đều là inlining.

## 10. Recursion và inlining

Method tự gọi chính nó hoặc gọi qua chuỗi method đệ quy không thể được mở rộng vô hạn trong mã máy. JIT có thể inline một số mức đệ quy khi có lợi, nhưng phải giới hạn độ sâu và kích thước code.

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

Compiler có thể tối ưu một số trường hợp nhỏ hoặc inline một phần call chain, nhưng không có nghĩa toàn bộ recursion được biến thành một đoạn mã hữu hạn bằng cách mở rộng tất cả lời gọi. Nếu cần tránh chi phí đệ quy hoặc stack depth, hãy đánh giá thuật toán lặp; đừng dựa vào giả định JIT sẽ tự chuyển recursion thành loop.

## 11. Inlining và deoptimization

### 11.1 Speculative inlining

Với virtual call site monomorphic, JIT có thể inline implementation thường gặp và thêm guard kiểm tra receiver type. Đây là **speculative optimization**: compiler tối ưu dựa trên profile nhưng vẫn giữ cách xử lý khi giả định sai.

Ví dụ, lúc biên dịch call site chỉ thấy `DecimalFormatter`. Mã máy có thể kiểm tra receiver có đúng class đó không, rồi chạy phần thân `format()` đã inline. Nếu receiver khác xuất hiện, JVM đi vào fallback hoặc kích hoạt uncommon trap/deoptimization tùy tình huống.

### 11.2 Khi profile thay đổi

Nếu workload sau đó đưa `HexFormatter` vào call site, guard có thể thất bại. JVM cần tiếp tục chạy đúng implementation theo Java dispatch semantics. Runtime có thể:

- Đi vào đường gọi tổng quát/fallback.
- Ghi nhận type mới trong profile.
- Deoptimize compiled frame nếu mã hiện tại không thể tiếp tục an toàn theo giả định cũ.
- Biên dịch lại với profile đa hình mới hoặc một chiến lược khác.

Không phải mọi receiver type mới đều bắt buộc gây deoptimization; hành vi phụ thuộc cấu trúc guard, inline cache và compiler.

### 11.3 Deoptimization tái dựng logical frame

Khi deoptimization xảy ra, JVM dùng metadata của compiled code để tái dựng trạng thái Java cần thiết: logical frames, local variables, operand stack và vị trí bytecode. Method đã inline có thể xuất hiện trở lại như logical frame trong stack trace hoặc debugger dù trước đó không có native frame riêng.

Điều này giúp JVM giữ đúng ngữ nghĩa exception, stack trace và tiếp tục thực thi khi speculative assumption không còn đúng.

## 12. Synchronized, exception và stack trace sau inlining

### 12.1 Synchronized method

Inlining một synchronized method không cho phép JVM bỏ qua monitor semantics. Compiler phải bảo toàn việc lấy và nhả monitor theo ngữ nghĩa của method. Nếu chứng minh object không thể được chia sẻ hoặc lock không thể bị tranh chấp, một số lock operation có thể được tối ưu bằng escape analysis/lock elimination; đó là tối ưu riêng có điều kiện.

### 12.2 Exception và finally

Inlining phải giữ đúng vùng bảo vệ của exception table, thứ tự catch handler và hành vi `finally`. Nếu callee ném exception, caller vẫn quan sát exception theo ngữ nghĩa Java như thể method được gọi bình thường. JIT có thể hợp nhất code path, nhưng không được thay đổi loại exception hoặc thứ tự side effect quan sát được.

### 12.3 Stack trace và debugger

Một method đã inline có thể không có native stack frame riêng. Tuy vậy, JVM lưu metadata để công cụ runtime có thể tái dựng logical inline frames khi cần. Stack trace Java thường vẫn hiển thị các method đã inline theo ngữ nghĩa Java, nhưng chi tiết hiển thị phụ thuộc JVM, trạng thái tối ưu và công cụ quan sát.

Vì thế, không nên dùng việc một method xuất hiện hay không xuất hiện trong một native profiler stack làm bằng chứng duy nhất rằng method đã được inline. Hãy kết hợp compilation log, JFR và profiler hỗ trợ inline frame.

## 13. Quan sát quyết định inlining trên HotSpot

### 13.1 PrintCompilation và PrintInlining

HotSpot cung cấp diagnostic flags để xem method được biên dịch và lý do inline/not-inline:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

`PrintCompilation` cho biết compilation event, tier và method. `PrintInlining` in cây lời gọi và thông tin compiler có inline callee hay không. Tùy phiên bản, output có thể có lý do như `inline`, `hot`, `too big`, `virtual call`, `callee is too large` hoặc `not inlineable`.

Các chuỗi lý do và format không phải API ổn định giữa mọi phiên bản JDK. Hãy đọc output của đúng runtime đang chạy. Diagnostic logging có thể tạo nhiều output và ảnh hưởng thời gian chạy; không nên bật trong phép đo production latency thông thường.

### 13.2 Log compilation XML

HotSpot có thể ghi log compilation chi tiết:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml \
     -jar app.jar
```

Log này có thể được phân tích bằng JITWatch để xem compilation, inline tree, nmethod và một số thông tin liên quan. Cờ, schema và cách phân tích phụ thuộc phiên bản HotSpot/JITWatch.

### 13.3 JFR

JFR giúp đặt compilation và hoạt động method vào bối cảnh workload:

```bash
jcmd <pid> JFR.start name=runtime settings=profile duration=60s filename=runtime.jfr
jfr summary runtime.jfr
jfr print --events jdk.Compilation runtime.jfr
```

Event `jdk.Compilation` có thể cung cấp thông tin về compilation tùy JDK và recording settings. JFR hữu ích để liên hệ thời điểm compilation với CPU sample, thread state, allocation và GC. Để xem lý do inline/not-inline chi tiết, `PrintInlining` hoặc compilation log thường trực tiếp hơn.

### 13.4 javap không cho biết JIT đã inline

Dùng:

```bash
javap -c -p com.acme.PriceCalculator
```

`javap` hiển thị bytecode đã lưu trong class file, ví dụ `invokevirtual` hoặc `invokestatic`. Nó không hiển thị quyết định inline của JIT trong một lần chạy cụ thể. Bytecode vẫn có lệnh invoke dù JIT có thể đã inline method khi thực thi.

## 14. Đo tác động của inlining bằng JMH

### 14.1 Vì sao benchmark tự viết dễ sai?

Một benchmark dùng `System.nanoTime()` quanh vài lần gọi method có thể đo nhầm:

- Class loading và initialization.
- Interpreter trước warmup.
- JIT compilation và OSR.
- Dead-code elimination nếu kết quả không được sử dụng.
- Constant folding nếu input luôn là hằng.
- Noise do scheduler, CPU frequency scaling và GC.

Inlining còn làm cho benchmark so sánh hai method nhỏ trở nên khó: cả hai có thể được inline và tối ưu thành cùng một đoạn mã, dù source code có cấu trúc gọi khác nhau.

### 14.2 Benchmark đại diện

Ví dụ JMH đơn giản:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class InlineBenchmark {
    private int value = 17;

    private int addOne(int input) {
        return input + 1;
    }

    @Benchmark
    public int callSmallMethod() {
        return addOne(value);
    }

    @Benchmark
    public int inlineEquivalent() {
        return value + 1;
    }
}
```

JIT có thể inline `addOne()` và khiến hai benchmark tương đương ở mã máy. Điều đó không phải benchmark thất bại; nó phản ánh tối ưu mà ứng dụng thực tế cũng có thể nhận được. Hãy kiểm tra compilation log để hiểu mã đã được tối ưu ra sao.

### 14.3 Thí nghiệm có kiểm soát

JMH có annotation `@CompilerControl` cho một số thí nghiệm điều khiển compilation, ví dụ ngăn inline một method trong benchmark:

```java
import org.openjdk.jmh.annotations.CompilerControl;

@CompilerControl(CompilerControl.Mode.DONT_INLINE)
private int addOneNoInline(int input) {
    return input + 1;
}
```

Đây là công cụ thí nghiệm để so sánh một đường có/không inline; nó làm thay đổi điều kiện tối ưu và không đại diện hoàn toàn cho ứng dụng production. Không dùng annotation hoặc cờ ép no-inline như một tối ưu mặc định trong mã nghiệp vụ.

### 14.4 Quy tắc benchmark

- Dùng warmup và nhiều fork để tách compilation state giữa các lần chạy.
- Dùng input đại diện, tránh chỉ benchmark một receiver type nếu production đa hình.
- Trả về kết quả hoặc dùng `Blackhole` để ngăn dead-code elimination.
- Đo throughput và latency theo mục tiêu thực tế.
- Quan sát allocation, GC và CPU profile song song.
- Chạy trên cùng JDK, flags, phần cứng và cấu hình CPU quota.
- Không bật diagnostic log nặng trong lượt đo chính thức; dùng một lượt riêng để hiểu compiler decision.
- Đừng kết luận một tối ưu tốt chỉ từ benchmark micro rất nhỏ; kiểm chứng bằng workload ứng dụng.

## 15. Khi nào nên tối ưu thiết kế để hỗ trợ inlining?

Không nên viết lại mọi method chỉ để “giúp JIT inline”. Có thể cân nhắc các nguyên tắc sau khi profile cho thấy call site nóng:

- Giữ method hot-path nhỏ, rõ trách nhiệm và tránh nhồi nhiều nhánh hiếm gặp vào cùng một callee nếu làm inline code phình lớn.
- Tránh tạo quá nhiều implementation receiver tại một call site nếu kiến trúc cho phép gom hoặc phân vùng workload hợp lý.
- Để interface abstraction khi nó giúp thiết kế; JIT có thể devirtualize khi profile ổn định. Không loại bỏ abstraction chỉ vì lo virtual call.
- Tránh thêm wrapper method không cần thiết trong hot path nếu chúng không mang lại giá trị thiết kế hoặc khả năng tái sử dụng.
- Không biến method lớn thành hàng loạt method cực nhỏ chỉ để mong mọi method được inline; compiler có heuristic và code growth budget.
- Giữ side effect và synchronization rõ ràng để compiler có thể tối ưu khi điều kiện an toàn.
- Đo trước và sau trên workload thật; nếu bottleneck là I/O, memory bandwidth hoặc lock contention, inlining có thể không tạo khác biệt đáng kể.

## 16. Các tình huống thường gặp

| Dấu hiệu | Cách hiểu có thể có | Bằng chứng cần xem |
|---|---|---|
| Method nhỏ nằm trong hot loop | Inlining có thể giảm call overhead và mở tối ưu xuyên method. | CPU profile, `PrintInlining`, JMH. |
| Interface call không được inline | Call site có thể polymorphic/megamorphic hoặc profile chưa đủ. | Receiver type profile, inline log. |
| `too big` trong inline log | Callee vượt heuristic/code growth budget ở call site đó. | Kích thước method, tần suất gọi, tier và caller. |
| Nhiều inline nhưng hiệu năng giảm | Code bloat, instruction-cache pressure hoặc compile cost tăng. | CPU profile, code size/Code Cache, benchmark. |
| Hiệu năng thay đổi khi workload thay đổi | Type profile thay đổi có thể làm guard fail, deopt hoặc recompile. | Compilation/deoptimization log, JFR, receiver distribution. |
| Stack trace hiển thị method inline | JVM tái dựng logical frame từ metadata. | Stack trace/JFR và compilation log. |
| `javap` vẫn thấy `invokevirtual` | Đó là bytecode gốc; JIT có thể inline ở runtime. | `PrintInlining` hoặc JIT compilation log. |
| JIT không inline method native | Native boundary hoặc intrinsic policy có thể chi phối. | Compiler log và tài liệu intrinsic của JDK cụ thể. |

## 17. Quy trình điều tra chi phí gọi phương thức

1. Dùng CPU profiler hoặc JFR xác định method/call site thực sự nóng.
2. Xem bytecode và loại invocation bằng `javap -c -p` để hiểu dispatch semantics.
3. Bật `PrintCompilation` và `PrintInlining` trên môi trường thử nghiệm để xem compiler đã inline hay từ chối.
4. Nếu là virtual/interface call, kiểm tra số lượng receiver type và tính ổn định của profile.
5. Đánh giá các tối ưu liên phương thức có thể xuất hiện: constant propagation, dead-code elimination, escape analysis, lock elimination và loop optimization.
6. Nếu inline bị từ chối, đọc lý do và cân nhắc code size, call-site hotness, polymorphism, recursion hoặc compiler budget.
7. Nếu workload thay đổi, kiểm tra guard failure, deoptimization và recompilation.
8. Benchmark bằng JMH với warmup/fork và dữ liệu đại diện; kiểm tra cả throughput, latency, allocation và GC.
9. Chỉ thay đổi thiết kế hoặc JVM flags khi có bằng chứng và xác nhận lợi ích ở cấp ứng dụng.

## 18. Những điểm cần ghi nhớ

- Inlining là tối ưu JIT thay method call bằng phần thân callee trong vùng code của caller.
- Lợi ích không chỉ là bỏ call/return; quan trọng là mở cơ hội tối ưu liên phương thức.
- JIT cân nhắc hotness, profile call site, receiver type, kích thước callee, độ sâu inline và ngân sách code growth.
- `invokestatic`/`invokespecial` thường có đích rõ hơn; `invokevirtual`/`invokeinterface` có thể cần devirtualization và type guard.
- Monomorphic call site dễ inline hơn; polymorphic có thể inline nhiều target; megamorphic thường khó inline có lợi.
- `final`, `private` và `static` giúp suy luận target nhưng không phải lệnh bắt buộc inline.
- Inlining có thể mở constant propagation, dead-code elimination, bounds-check elimination, escape analysis, scalar replacement, lock optimization và loop optimization.
- Inline quá nhiều làm code bloat, tăng compile time, register pressure, instruction-cache pressure và Code Cache usage.
- Speculative inlining dựa trên profile cần guard; nếu giả định thay đổi, JVM có thể fallback, deoptimize hoặc recompile.
- Inlining phải bảo toàn exception, finally, monitor semantics và hành vi Java quan sát được.
- `javap` cho thấy bytecode, không cho biết JIT đã inline trong runtime. Dùng `PrintInlining`, compilation log và JFR để quan sát.
- Dùng JMH với warmup/fork và workload đại diện; tránh benchmark tự viết quá nhỏ hoặc kết luận chỉ từ một con số.

Khi một lời gọi method xuất hiện trong hot path, hãy xem cả chi phí gọi lẫn cơ hội tối ưu bị chặn bởi ranh giới method. Inlining có thể giúp JIT loại bỏ dispatch và đơn giản hóa toàn bộ đường tính toán, nhưng cũng có thể làm mã phình và tăng chi phí runtime. Quyết định đúng phải dựa trên profile, inline log và benchmark phản ánh workload thực tế.
