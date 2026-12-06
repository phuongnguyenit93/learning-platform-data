# Loại bỏ mã chết, gộp hằng và tối ưu vòng lặp

## Mục tiêu bài học

Một chương trình Java có thể chứa phép tính mà kết quả không bao giờ được sử dụng, nhánh không thể chạy, giá trị hằng được tính đi tính lại hoặc vòng lặp thực hiện nhiều thao tác dư thừa. Compiler có thể loại bỏ hoặc biến đổi các phần mã đó để giảm số lệnh CPU, số lần truy cập bộ nhớ và chi phí điều khiển luồng.

Các tối ưu này xuất hiện ở nhiều giai đoạn. `javac` có thể thực hiện một số phép gộp hằng và loại bỏ mã ngay khi tạo bytecode. Khi ứng dụng chạy, JIT compiler của JVM có thêm thông tin về kiểu dữ liệu, nhánh thường gặp và hành vi runtime để thực hiện tối ưu sâu hơn. Nếu giả định dựa trên profile không còn đúng, JVM có thể deoptimize và quay lại một dạng thực thi ít tối ưu hơn để giữ nguyên ngữ nghĩa Java.

Bài học tập trung vào ba nhóm kỹ thuật: **dead code elimination**, **constant folding/constant propagation** và **loop optimization**. Sau bài học, bạn có thể:

- Phân biệt tối ưu ở thời điểm biên dịch Java với tối ưu JIT khi chạy.
- Xác định mã chết, dead store và các phép tính có thể bị loại bỏ.
- Giải thích constant folding, constant propagation và strength reduction.
- Nhận diện loop invariant code motion, induction variable, loop unrolling và loop unswitching.
- Hiểu range check elimination, bounds check và vectorization ở mức khái niệm.
- Nhận diện các ràng buộc ngữ nghĩa khiến compiler không thể biến đổi vòng lặp tùy ý.
- Quan sát hoạt động biên dịch và đánh giá tối ưu bằng JMH, JFR và công cụ HotSpot.
- Giải thích deoptimization khi giả định tối ưu không còn đúng.

## 1. Tối ưu mã diễn ra ở những giai đoạn nào?

Mã Java đi qua nhiều giai đoạn trước khi CPU thực thi:

```mermaid
flowchart TD
    A["Java source"] --> B["javac: kiểm tra và biên dịch"]
    B --> C["Bytecode trong class file"]
    C --> D["JVM loading / verification"]
    D --> E["Interpreter và profiling"]
    E --> F["JIT compiler"]
    F --> G["Mã máy đã tối ưu"]
    G --> H["CPU thực thi"]
    G --> I{"Giả định tối ưu còn đúng?"}
    I -->|"Có"| H
    I -->|"Không"| J["Deoptimization / uncommon trap"]
    J --> E
```

### 1.1. Tối ưu của javac

`javac` có thể tính trước biểu thức hằng, gộp chuỗi literal, chọn bytecode phù hợp và bỏ một số cấu trúc không cần thiết. Ví dụ:

```java
static int answer() {
    return 20 + 22;
}
```

Compiler có thể ghi trực tiếp hằng `42` vào bytecode thay vì sinh hai lệnh nạp `20`, `22` rồi cộng. Tuy nhiên, `javac` không thực hiện mọi tối ưu như một native compiler tối ưu hóa C/C++. Nhiều tối ưu quan trọng được dành cho JIT khi có thông tin runtime.

### 1.2. Tối ưu của JIT

JIT compiler quan sát chương trình khi chạy. HotSpot có thể dùng interpreter và các mức biên dịch C1/C2 trong tiered compilation. Khi phương thức hoặc vòng lặp đủ nóng, JIT có thể:

- Gộp hằng dựa trên giá trị runtime đã chứng minh.
- Loại bỏ phép tính và store không ảnh hưởng kết quả quan sát được.
- Inline lời gọi phương thức để mở rộng phạm vi tối ưu.
- Đưa phép tính bất biến ra ngoài vòng lặp.
- Loại bỏ biến đếm hoặc phép nhân lặp lại.
- Unroll hoặc unswitch vòng lặp nếu có lợi.
- Loại bỏ một số bounds check hoặc vector hóa phép tính phù hợp.

Không phải mọi phương thức đều được JIT biên dịch, và không phải mọi tối ưu đều được áp dụng. Kết quả phụ thuộc phiên bản JDK, JVM implementation, kiến trúc CPU, profile, cờ runtime và hình dạng mã.

### 1.3. Vì sao phải giữ ngữ nghĩa Java?

Compiler chỉ được biến đổi chương trình khi hành vi quan sát được vẫn phù hợp với quy tắc Java. Một phép tính có vẻ không dùng kết quả vẫn có thể ném exception; một lần ghi field có vẻ dư thừa vẫn có thể được thread khác quan sát; một vòng lặp có thể có overflow hoặc truy cập mảng sai chỉ số.

Vì vậy, “mã trông không cần thiết” chưa chắc là mã chết. Cần phân tích side effect, exception, thứ tự đánh giá, volatile, synchronization và khả năng aliasing trước khi kết luận.

## 2. Dead code elimination là gì?

**Dead code elimination (DCE)** là tối ưu loại bỏ những lệnh hoặc đường thực thi không ảnh hưởng đến kết quả quan sát được của chương trình. DCE có thể xảy ra ở cấp câu lệnh, phép gán, nhánh hoặc cả một vùng mã.

### 2.1. Unreachable code

Một nhánh không thể được thực thi có thể bị loại bỏ:

```java
static int select() {
    if (false) {
        return expensiveCalculation();
    }
    return 7;
}
```

Điều kiện là hằng `false`, nên nhánh đầu không thể chạy. Compiler có thể loại bỏ lời gọi `expensiveCalculation()` khỏi mã được tạo.

Ví dụ với điều kiện phụ thuộc runtime:

```java
static int select(boolean enabled) {
    if (enabled) {
        return 10;
    }
    return 7;
}
```

Ở đây cả hai nhánh đều có thể xảy ra theo đầu vào. JIT có thể tối ưu một đường chạy phổ biến dựa trên profile, nhưng phải giữ cách xử lý khi đường còn lại xuất hiện, chẳng hạn bằng guard và deoptimization.

### 2.2. Dead assignment và dead store

Một phép gán là dead store nếu giá trị được ghi không bao giờ được đọc trước khi bị ghi đè hoặc trước khi biến/object không còn quan sát được.

```java
static int calculate() {
    int value = 10;
    value = 20;
    return value;
}
```

Phép gán `value = 10` không ảnh hưởng kết quả vì giá trị bị ghi đè trước khi đọc. Compiler có thể giữ lại duy nhất giá trị `20`.

Ví dụ khác:

```java
static int calculate(int input) {
    int temporary = input * 2;
    temporary = input + 5;
    return temporary;
}
```

Phép nhân đầu tiên không cần thiết nếu nó không có side effect và kết quả không được dùng. JIT có thể loại bỏ phép nhân.

### 2.3. Dead computation

Nếu kết quả của một phép tính không được dùng và bản thân phép tính không có side effect, compiler có thể loại bỏ nó:

```java
static int result(int input) {
    int unused = input * 100;
    return input + 1;
}
```

Phép nhân có thể bị loại bỏ. Tuy nhiên, không thể áp dụng quy tắc này cho mọi lời gọi phương thức hoặc mọi phép toán. Lời gọi có thể ghi dữ liệu, gửi request, log, ném exception hoặc tương tác với native code.

### 2.4. DCE không được phép xóa side effect

```java
static int compute() {
    System.out.println("audit");
    return 42;
}
```

Nếu caller bỏ qua giá trị trả về, JVM vẫn phải giữ hành vi in ra console. Lời gọi `println` có side effect quan sát được.

Các thao tác thường có side effect hoặc có thể quan sát:

- Ghi vào field có thể được thread khác hoặc mã khác đọc.
- Ghi vào `volatile` field.
- Gọi I/O, network, database hoặc logging.
- Gọi native/JNI hoặc API bên ngoài mà compiler không thể chứng minh là thuần.
- Đồng bộ hóa và thao tác monitor có ảnh hưởng đến quan hệ happens-before.
- Ném exception có thể được chương trình bắt hoặc quan sát.
- Gọi phương thức có side effect mà JIT không thể loại bỏ một cách an toàn.

Compiler có thể inline và phân tích một lời gọi để chứng minh side effect không thể xảy ra hoặc không quan sát được. Nhưng không được mặc định rằng mọi lời gọi không dùng return value đều bị xóa.

## 3. Exception và thứ tự đánh giá giới hạn DCE

Java có thứ tự đánh giá biểu thức xác định. Một biểu thức có thể không dùng kết quả nhưng vẫn ném exception hoặc tạo hành vi quan sát được.

Ví dụ:

```java
static int divideAndIgnore(int value) {
    int ignored = value / 0;
    return 5;
}
```

Phép chia cho 0 trên kiểu integer ném `ArithmeticException`. Compiler không thể đơn giản bỏ phép chia và luôn trả về `5`, vì như vậy sẽ làm mất exception.

Với truy cập mảng:

```java
static int readAndIgnore(int[] values, int index) {
    int ignored = values[index];
    return 0;
}
```

Nếu `values` là `null` hoặc `index` ngoài phạm vi, chương trình phải ném exception. Compiler chỉ được loại bỏ phép đọc nếu có thể chứng minh rằng việc loại bỏ không thay đổi hành vi quan sát được trên các đường chạy liên quan.

### 3.1. Null check và bounds check

JIT có thể loại bỏ một số kiểm tra null hoặc giới hạn mảng khi đã chứng minh chúng là dư thừa. Nhưng nếu kiểm tra là cách duy nhất để bảo đảm exception đúng thời điểm, compiler phải giữ hành vi tương đương.

Ví dụ:

```java
static int first(int[] values) {
    if (values == null) {
        return -1;
    }
    return values[0];
}
```

Sau nhánh `values == null`, JIT biết reference không null trên đường tiếp tục. Nó có thể loại bỏ một số null check lặp lại, nhưng vẫn phải giữ bounds check nếu chưa chứng minh mảng có ít nhất một phần tử.

### 3.2. `finally` và cleanup

Đoạn cleanup trong `finally` là hành vi có thể quan sát và phải được bảo toàn dù phương thức return hoặc ném exception:

```java
static int process() {
    try {
        return 10;
    } finally {
        auditClose();
    }
}
```

JIT có thể biến đổi cách biểu diễn bytecode/mã máy, nhưng không thể xóa `auditClose()` nếu lời gọi có side effect cần được thực hiện theo ngữ nghĩa chương trình.

## 4. Constant folding và constant propagation

Hai kỹ thuật thường đi cùng nhau nhưng không giống nhau:

- **Constant folding:** tính trước biểu thức mà toán hạng đã biết là hằng.
- **Constant propagation:** lan truyền giá trị hằng đã biết đến các vị trí sử dụng, giúp đơn giản hóa biểu thức và mở ra cơ hội DCE.

### 4.1. Constant folding

```java
static int calculate() {
    return (12 * 3) + (40 - 4);
}
```

Compiler có thể tính trước biểu thức thành `72`. Bytecode hoặc mã máy cuối cùng có thể chỉ cần nạp giá trị kết quả.

Constant folding có thể áp dụng cho số nguyên, số thực, boolean, so sánh và một số biểu thức chuỗi theo quy tắc ngôn ngữ. Phạm vi thực hiện phụ thuộc giai đoạn compiler và khả năng chứng minh giá trị.

### 4.2. Constant propagation

```java
static int calculate() {
    final int base = 10;
    final int factor = 4;
    int result = base * factor;
    return result + 2;
}
```

Compiler có thể lan truyền `base = 10`, `factor = 4`, rồi gộp toàn bộ thành `42`.

Từ khóa `final` không tự động có nghĩa mọi giá trị là compile-time constant. Ví dụ:

```java
static final int LIMIT = readConfiguration();
```

`LIMIT` là final nhưng giá trị được tính ở runtime. JIT có thể biết giá trị sau class initialization trong một số trường hợp, nhưng không nên coi nó là hằng compile-time theo quy tắc ngôn ngữ.

### 4.3. Kết hợp propagation và DCE

```java
static int calculate(int input) {
    final int multiplier = 0;
    int temporary = input * multiplier;
    int result = temporary + 9;
    return result;
}
```

Constant propagation xác định `multiplier` bằng 0. Constant folding biến phép nhân thành 0. Sau đó DCE và simplification có thể loại bỏ `temporary` và trả trực tiếp `9`.

```mermaid
flowchart TD
    A["input * 0"] --> B["Constant propagation: multiplier = 0"]
    B --> C["Constant folding: kết quả = 0"]
    C --> D["Simplification: 0 + 9 = 9"]
    D --> E["Dead code elimination: bỏ temporary"]
    E --> F["return 9"]
```

### 4.4. Quy tắc số nguyên và overflow

Java integer arithmetic có overflow theo độ rộng kiểu; kết quả được giữ trong biểu diễn hai bù với độ rộng 32 bit cho `int` và 64 bit cho `long`. Compiler phải bảo toàn ngữ nghĩa này.

Ví dụ:

```java
int maximum = Integer.MAX_VALUE;
int wrapped = maximum + 1;
System.out.println(wrapped); // Integer.MIN_VALUE
```

Không được tối ưu phép cộng này như phép toán số nguyên vô hạn rồi cho ra một kết quả lớn hơn miền `int`. Khi biến đổi biểu thức, compiler phải giữ overflow theo Java.

### 4.5. Floating point, NaN và signed zero

Phép toán `float`/`double` có các quy tắc IEEE 754, gồm `NaN`, vô cực và `+0.0`/`-0.0`. Compiler không được áp dụng đại số thực một cách tùy tiện nếu làm thay đổi kết quả bit hoặc hành vi so sánh.

Ví dụ:

```java
double value = Double.NaN;
System.out.println(value == value); // false
System.out.println(value != value); // true
```

Với signed zero, `0.0 == -0.0` trả về true, nhưng một số phép toán như `1.0 / 0.0` và `1.0 / -0.0` cho kết quả khác dấu vô cực. Không thể bỏ qua dấu của zero nếu nó ảnh hưởng kết quả.

Từ Java 17, floating-point evaluation đã luôn strict theo JEP 306; ở các phiên bản cũ hơn, `strictfp` và quy tắc giá trị trung gian có vai trò khác. Dù ở phiên bản nào, tối ưu phải tuân thủ ngữ nghĩa của phiên bản Java mục tiêu.

### 4.6. String constant folding

Biểu thức nối chuỗi từ các constant expression có thể được tính ở compile time:

```java
static String label() {
    return "JVM" + " " + "runtime";
}
```

Compiler có thể gộp thành literal `"JVM runtime"`. Nếu một toán hạng phụ thuộc dữ liệu runtime, phép nối được thực hiện lúc chạy; javac có thể sinh `StringBuilder` hoặc `invokedynamic` tùy phiên bản JDK.

## 5. Loop optimization: vì sao vòng lặp là mục tiêu quan trọng?

Vòng lặp thường nằm trên hot path vì cùng một đoạn mã được thực hiện nhiều lần. Một thao tác dư thừa trong mỗi iteration có thể tạo chi phí lớn khi nhân với hàng triệu lần lặp.

JIT có thể tối ưu vòng lặp bằng cách:

- Đưa phép tính không đổi ra ngoài vòng lặp.
- Đơn giản hóa biến đếm và loại bỏ biến phụ.
- Thay phép nhân lặp bằng phép cộng tăng dần.
- Gộp hoặc unroll một số iteration.
- Chuyển điều kiện ít thay đổi ra ngoài vòng lặp.
- Loại bỏ bounds check lặp lại khi chứng minh được giới hạn.
- Vector hóa nhiều phép toán độc lập thành một lệnh SIMD hoặc nhóm lệnh phù hợp.

Các kỹ thuật này phụ thuộc cấu trúc vòng lặp, aliasing, kiểu dữ liệu, profile và khả năng của compiler/CPU.

## 6. Loop invariant code motion

**Loop invariant code motion (LICM)** đưa biểu thức có giá trị không đổi qua các iteration ra ngoài vòng lặp, tránh tính đi tính lại.

Ví dụ:

```java
static long sumScaled(int[] values, int scale) {
    long sum = 0;
    for (int i = 0; i < values.length; i++) {
        long factor = (long) scale * 1000;
        sum += values[i] * factor;
    }
    return sum;
}
```

`scale * 1000` không thay đổi theo `i`. Compiler có thể đưa phép tính này ra trước vòng lặp:

```java
static long sumScaledOptimized(int[] values, int scale) {
    long sum = 0;
    long factor = (long) scale * 1000;
    for (int i = 0; i < values.length; i++) {
        sum += values[i] * factor;
    }
    return sum;
}
```

Số lần tính `factor` giảm từ một lần mỗi iteration xuống một lần trước vòng lặp.

### 6.1. Điều kiện để đưa biểu thức ra ngoài

Compiler phải bảo đảm biểu thức thực sự bất biến và việc di chuyển không thay đổi hành vi:

- Các toán hạng không thay đổi giữa các iteration.
- Không có alias hoặc thread khác làm giá trị thay đổi theo cách phải quan sát.
- Việc tính sớm không làm exception xuất hiện ở thời điểm khác có thể quan sát.
- Không thay đổi thứ tự side effect.
- Không vi phạm quy tắc volatile hoặc synchronization.

Ví dụ, nếu một biểu thức đọc `volatile` field trong mỗi iteration, compiler không thể tùy tiện đọc một lần trước vòng lặp rồi dùng lại, vì thread khác có thể cập nhật volatile field giữa các iteration.

## 7. Induction variable và strength reduction

**Induction variable** là biến thay đổi theo quy luật đều đặn qua mỗi iteration, thường là biến đếm của vòng lặp. Compiler có thể dùng quy luật đó để đơn giản hóa phép tính.

Ví dụ:

```java
static int sumEveryOther(int[] values) {
    int sum = 0;
    for (long i = 0; i < values.length; i++) {
        long offset = i * 2;
        if (offset < values.length) {
            sum += values[(int) offset];
        }
    }
    return sum;
}
```

Nếu vòng lặp được cấu trúc để `i` tăng 1 và `offset` luôn bằng `2 * i`, compiler có thể duy trì offset bằng phép cộng 2 thay vì nhân 2 ở mỗi iteration. Đây là **strength reduction**: thay phép toán tương đối tốn kém bằng phép toán rẻ hơn khi ngữ nghĩa cho phép.

Một cách viết trực tiếp tương đương trong điều kiện chỉ số hợp lệ:

```java
static int sumEveryOtherOptimized(int[] values) {
    int sum = 0;
    for (long offset = 0; offset < values.length; offset += 2) {
        sum += values[(int) offset];
    }
    return sum;
}
```

Hai phiên bản trên chỉ tương đương nếu logic đầu vào và phạm vi chỉ số được xác định như dự kiến. Trong thực tế, hãy kiểm tra điều kiện dừng, overflow của biến đếm và các trường hợp mảng rỗng/lẻ trước khi tự viết lại.

### 7.1. Induction variable elimination

Nếu một biến chỉ là bản sao có thể suy ra từ biến đếm chính, compiler có thể loại bỏ biến phụ và tính giá trị cần thiết từ biến còn lại. Điều này giảm số local value và phép cập nhật trong loop.

Ví dụ:

```java
for (int i = 0, j = 0; i < n; i++, j += 4) {
    use(j);
}
```

Nếu `j` luôn bằng `4 * i` và không có hành vi khác phụ thuộc vào giá trị trung gian, compiler có thể tái biểu diễn vòng lặp bằng một induction variable. Khả năng cụ thể phụ thuộc compiler và các giới hạn kiểu số.

## 8. Loop unrolling

**Loop unrolling** mở rộng thân vòng lặp để xử lý nhiều iteration trong một lần kiểm tra điều kiện. Mục tiêu là giảm chi phí nhánh và cập nhật biến đếm, đồng thời tạo cơ hội cho instruction-level parallelism hoặc vectorization.

Vòng lặp ban đầu:

```java
static int sum(int[] values) {
    int total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

Một dạng unroll hệ số 4 có thể trông như sau:

```java
static int sumUnrolled(int[] values) {
    int total = 0;
    int i = 0;
    int limit = values.length - values.length % 4;

    for (; i < limit; i += 4) {
        total += values[i];
        total += values[i + 1];
        total += values[i + 2];
        total += values[i + 3];
    }

    for (; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

Vòng lặp đầu xử lý nhóm bốn phần tử; vòng lặp sau xử lý phần dư. Đây là ví dụ minh họa, không phải khẳng định rằng viết tay luôn nhanh hơn. JIT có thể tự unroll vòng lặp đơn giản và có thể tối ưu phiên bản gốc tốt hơn phiên bản viết tay.

### 8.1. Lợi ích và đánh đổi

Lợi ích có thể có:

- Ít lần kiểm tra điều kiện và nhảy hơn.
- Ít lần cập nhật induction variable hơn.
- Có thêm cơ hội thực hiện nhiều phép tính độc lập song song.

Đánh đổi:

- Code size tăng, gây áp lực instruction cache.
- Register pressure tăng và có thể dẫn đến spill.
- Phần xử lý remainder làm mã phức tạp hơn.
- Unroll quá nhiều có thể làm hiệu năng giảm.

Hệ số unroll tối ưu phụ thuộc CPU, compiler, kích thước loop body, dữ liệu và workload. Tránh hard-code một hệ số chỉ dựa trên benchmark nhỏ.

## 9. Loop unswitching và loop peeling

### 9.1. Loop unswitching

Loop unswitching đưa một điều kiện không đổi trong vòng lặp ra ngoài, tạo hai phiên bản loop tương ứng với hai giá trị của điều kiện.

Ví dụ:

```java
static int transform(int[] values, boolean doubleValues) {
    int sum = 0;
    for (int value : values) {
        if (doubleValues) {
            sum += value * 2;
        } else {
            sum += value;
        }
    }
    return sum;
}
```

Nếu `doubleValues` không thay đổi trong khi loop chạy, một cách biến đổi khái niệm là:

```java
static int transformUnswitch(int[] values, boolean doubleValues) {
    int sum = 0;
    if (doubleValues) {
        for (int value : values) {
            sum += value * 2;
        }
    } else {
        for (int value : values) {
            sum += value;
        }
    }
    return sum;
}
```

Phiên bản sau kiểm tra điều kiện một lần trước loop, thay vì mỗi iteration. JIT có thể thực hiện biến đổi tương tự nếu chứng minh điều kiện bất biến và ngân sách code size cho phép.

### 9.2. Loop peeling

Loop peeling tách một hoặc vài iteration đầu/cuối ra khỏi vòng lặp chính. Kỹ thuật này có thể giúp xử lý alignment, kiểm tra điều kiện biên hoặc tạo loop body đơn giản hơn cho tối ưu tiếp theo.

Ví dụ khái niệm: xử lý phần tử đầu tiên riêng để sau đó vòng lặp chính có thể dùng một điều kiện đơn giản hơn. Khi tự viết loop peeling, phải xử lý mảng rỗng và bảo đảm không truy cập phần tử ngoài giới hạn.

## 10. Bounds check elimination và range check elimination

Java kiểm tra giới hạn khi truy cập mảng. Điều này bảo đảm truy cập sai chỉ số ném `ArrayIndexOutOfBoundsException` thay vì đọc vùng nhớ tùy ý. Tuy nhiên, nếu compiler chứng minh chỉ số luôn hợp lệ, nó có thể loại bỏ một số kiểm tra lặp lại.

Ví dụ:

```java
static int sum(int[] values) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        sum += values[i];
    }
    return sum;
}
```

Với loop dạng chuẩn này, JIT thường có cơ hội chứng minh `0 <= i < values.length` trong thân loop và giảm số bounds check. Tùy compiler, kỹ thuật có thể được gọi là range check elimination hoặc bounds check elimination.

Ví dụ khó tối ưu hơn:

```java
static int sumAt(int[] values, int[] indexes) {
    int sum = 0;
    for (int i = 0; i < indexes.length; i++) {
        sum += values[indexes[i]];
    }
    return sum;
}
```

Ở đây chỉ số đến từ dữ liệu mảng `indexes`. Compiler không thể suy ra tất cả phần tử đều nằm trong phạm vi `values`; bounds check vẫn cần thiết trừ khi có thông tin bổ sung chứng minh điều đó.

### 10.1. Loop predication

Một số compiler có thể dùng kiểm tra điều kiện ở đầu hoặc một guard để chứng minh một nhóm truy cập mảng an toàn, sau đó giảm kiểm tra trong loop body. Trên HotSpot, các kỹ thuật như loop predication và range check elimination phụ thuộc dạng loop, phiên bản compiler và profile. Đây là chi tiết triển khai, không phải cam kết rằng mọi vòng lặp chuẩn đều có đúng một bounds check.

Không xóa kiểm tra biên bằng cách tự truy cập bộ nhớ không an toàn. Bounds check là một phần ngữ nghĩa an toàn của Java; tối ưu chỉ hợp lệ khi compiler chứng minh truy cập vẫn đúng.

## 11. Vectorization và SIMD

Vectorization biến nhiều phép toán độc lập trên các phần tử thành phép toán vector có thể xử lý nhiều giá trị trong một lệnh SIMD hoặc một nhóm lệnh phù hợp với CPU.

Ví dụ:

```java
static void add(float[] left, float[] right, float[] output) {
    for (int i = 0; i < left.length; i++) {
        output[i] = left[i] + right[i];
    }
}
```

Mỗi iteration độc lập nếu các mảng có vùng nhớ phù hợp và không có alias gây phụ thuộc dữ liệu. JIT có thể vector hóa một số loop như vậy trên CPU hỗ trợ SIMD.

### 11.1. Điều kiện thuận lợi

- Loop có cấu trúc đơn giản, thường là vòng đếm tăng đều.
- Các iteration độc lập, không phụ thuộc kết quả iteration trước.
- Truy cập bộ nhớ liên tục hoặc có stride compiler hỗ trợ.
- Kiểu dữ liệu và phép toán có hỗ trợ vector trên kiến trúc hiện tại.
- Không có side effect hoặc nhánh phức tạp cản trở vectorization.

### 11.2. Điều kiện có thể cản trở

- Mỗi iteration phụ thuộc kết quả của iteration trước, ví dụ prefix sum.
- Truy cập mảng gián tiếp hoặc có alias không thể phân tích.
- Có nhánh phức tạp trong loop body.
- Phép toán không có dạng vector phù hợp hoặc cần giữ chính xác thứ tự đánh giá.
- Loop quá nhỏ hoặc không đủ nóng để JIT đầu tư tối ưu.

Không nên khẳng định một loop đã vector hóa chỉ vì nó dùng `float[]` hoặc `int[]`. Cần kiểm tra compiler output/assembly hoặc đo trên workload có kiểm soát. Vectorization là khả năng phụ thuộc JIT và CPU; Java source không có cam kết portable rằng một loop cụ thể sẽ được vector hóa.

## 12. Các ràng buộc ngữ nghĩa khi tối ưu vòng lặp

### 12.1. Thứ tự phép tính và overflow

Compiler phải bảo toàn kết quả theo kiểu Java. Ví dụ:

```java
int sum = 0;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

`int` overflow theo modulo (2^{32}) ở mức bit. Một biến đổi sang phép cộng rộng hơn rồi kiểm tra ở cuối có thể thay đổi kết quả nếu không xử lý đúng quy tắc chuyển kiểu.

Với `long`, quy tắc tương tự theo 64 bit. Với floating point, việc đổi thứ tự phép cộng có thể thay đổi kết quả do làm tròn; compiler phải tuân thủ ngữ nghĩa floating-point của Java và các quy tắc tối ưu được phép.

### 12.2. Volatile và concurrency

```java
static volatile boolean running = true;

static void work() {
    while (running) {
        doUnitOfWork();
    }
}
```

Mỗi lần đọc `running` là một volatile read. Compiler không thể đơn giản đưa lần đọc ra ngoài loop rồi giữ giá trị cũ, vì thread khác có thể ghi `false` và volatile tạo quan hệ bộ nhớ cần được bảo toàn.

Với field thường không volatile, chương trình có data race có thể không có semantics mà lập trình viên mong đợi. Không nên dựa vào DCE hoặc loop optimization để sửa lỗi đồng bộ hóa; hãy dùng `volatile`, lock, atomic hoặc cơ chế concurrency phù hợp.

### 12.3. Aliasing và phụ thuộc dữ liệu

Nếu hai reference có thể trỏ đến cùng một mảng hoặc object, một lần ghi có thể ảnh hưởng lần đọc sau. Compiler cần phân tích aliasing trước khi đưa phép đọc ra ngoài loop hoặc đổi thứ tự thao tác.

Ví dụ:

```java
static void update(int[] source, int[] target) {
    for (int i = 0; i < source.length; i++) {
        target[i] = source[i] + 1;
    }
}
```

Nếu `source` và `target` có thể là cùng mảng, thứ tự đọc/ghi có ý nghĩa. Một biến đổi vector hoặc unroll phải giữ kết quả tương đương trong cả trường hợp alias được phép.

### 12.4. Exception và side effect trong loop

Compiler không thể di chuyển phép tính có thể ném exception ra ngoài loop nếu việc đó làm exception xuất hiện ở một iteration khác hoặc ngay cả khi loop không chạy. Tương tự, không được đổi thứ tự I/O, volatile access hoặc side effect theo cách chương trình có thể quan sát.

## 13. Profile-guided optimization và deoptimization

JIT có thể tối ưu dựa trên dữ liệu runtime. Ví dụ, profile cho thấy một nhánh gần như luôn đúng hoặc một lời gọi virtual thường chỉ nhận một kiểu receiver. Compiler có thể tạo mã nhanh cho trường hợp phổ biến và giữ guard cho trường hợp ngoại lệ.

```mermaid
flowchart TD
    A["Interpreter thu thập profile"] --> B["JIT tối ưu theo đường chạy phổ biến"]
    B --> C["Guard / giả định runtime"]
    C --> D{"Giả định còn đúng?"}
    D -->|"Có"| E["Tiếp tục mã tối ưu"]
    D -->|"Không"| F["Uncommon trap"]
    F --> G["Deoptimization"]
    G --> H["Tái dựng trạng thái Java"]
    H --> I["Interpreter hoặc mã ít tối ưu hơn"]
    I --> J["Profile mới"]
    J --> B
```

Ví dụ, JIT có thể tối ưu loop khi profile cho thấy một điều kiện gần như luôn có cùng giá trị. Nếu điều kiện đổi, guard có thể thất bại và JVM deoptimize để thực thi đường tổng quát đúng ngữ nghĩa.

Deoptimization không phải lỗi ứng dụng. Đây là cơ chế runtime dùng để khôi phục trạng thái Java khi giả định tối ưu không còn đúng. JVM có thể quay về interpreter, cập nhật profile rồi biên dịch lại với thông tin mới.

### 13.1. OSR cho loop đang chạy

Một vòng lặp dài có thể trở nên nóng trong khi phương thức đã ở giữa vòng lặp. On-Stack Replacement (OSR) cho phép JVM chuyển frame đang chạy sang mã máy được biên dịch cho vị trí tương ứng bên trong loop. Vì thế, một loop có thể được tối ưu mà không cần chờ lần gọi phương thức tiếp theo.

OSR, tiered compilation và deoptimization có thể cùng xuất hiện trong một lần chạy. Thời điểm và mức biên dịch phụ thuộc runtime, ngưỡng compile và workload.

## 14. Quan sát tối ưu bằng công cụ HotSpot

Không có một công cụ đơn lẻ cho biết tất cả quyết định tối ưu. Hãy kết hợp bytecode, compilation log, JFR và phép đo hiệu năng.

### 14.1. Xem bytecode với javap

```bash
javac LoopDemo.java
javap -c -p LoopDemo
```

`javap -c` cho thấy bytecode mà compiler Java tạo ra. Nó hữu ích để nhận diện:

- Lệnh nhánh và cấu trúc loop.
- Hằng số đã được javac gộp.
- `iinc`, truy cập mảng và lời gọi phương thức.
- Phép nối chuỗi hoặc các thao tác được biểu diễn bằng bytecode.

Nhưng `javap` không hiển thị mã máy JIT cuối cùng. Một loop còn nguyên trong bytecode vẫn có thể được unroll, vector hóa hoặc biến đổi sâu khi chạy.

### 14.2. PrintCompilation và PrintInlining

Trên HotSpot, có thể bật:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

`PrintCompilation` giúp biết phương thức nào được biên dịch và level compilation. `PrintInlining` cho biết lời gọi nào được inline hoặc bị từ chối, kèm lý do ở mức chi tiết tùy phiên bản.

Hai log này giúp xác định phương thức đã nóng chưa và helper/loop body có được inline không. Chúng không trực tiếp chứng minh một phép toán cụ thể đã bị loại bỏ.

### 14.3. LogCompilation và JITWatch

Một số bản HotSpot hỗ trợ ghi log biên dịch XML:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml -jar app.jar
```

File log có thể được phân tích bằng công cụ như JITWatch để xem compilation task, inlining và các thông tin compiler có trong log. Cờ và định dạng phụ thuộc bản HotSpot; kiểm tra hỗ trợ trên đúng JDK. Log có thể lớn, nên chỉ bật trong thời gian đo phù hợp.

### 14.4. Assembly và perfasm

Để xem mã máy, có thể dùng `-XX:+PrintAssembly` trên bản HotSpot phù hợp khi đã cài thư viện disassembler như `hsdis`. Một số môi trường benchmark dùng JMH perfasm profiler hoặc công cụ profiler hệ điều hành để xem assembly và hotspot.

Đây là công cụ chuyên sâu, phụ thuộc CPU, JDK build, quyền hệ thống và thư viện hỗ trợ. Không phải máy nào cũng có thể in assembly. Nếu không có disassembler, vẫn có thể thu được nhiều thông tin hữu ích từ JFR, compilation log và allocation/CPU profile.

## 15. Đo hiệu năng bằng JMH

Không nên đo tối ưu vòng lặp bằng một đoạn `System.nanoTime()` đơn giản rồi kết luận. JIT warmup, dead-code elimination, constant folding, CPU frequency, GC và OS scheduling có thể làm sai lệch kết quả.

Ví dụ benchmark JMH:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class LoopBenchmark {
    private final int[] values = new int[4096];

    public LoopBenchmark() {
        for (int i = 0; i < values.length; i++) {
            values[i] = i;
        }
    }

    @Benchmark
    public long ordinaryLoop() {
        long sum = 0;
        for (int i = 0; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    @Benchmark
    public long enhancedForLoop() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
```

JMH tiêu thụ giá trị trả về để hạn chế dead-code elimination. Ví dụ này cho phép so sánh hai cách viết loop có cùng mục đích; JIT có thể tối ưu chúng thành mã tương đương. Không giả định enhanced for luôn chậm hơn hoặc nhanh hơn vòng `for` dùng index.

### 15.1. Nguyên tắc benchmark

- Dùng warmup để JIT có thời gian biên dịch và profile.
- Chạy nhiều measurement iteration và nhiều fork.
- Giữ JDK, heap, CPU, dữ liệu và cấu hình giống nhau giữa các phiên bản.
- Đảm bảo kết quả được tiêu thụ; tránh benchmark bị DCE.
- Dùng dữ liệu đại diện, không chỉ một hằng số dễ bị constant folding.
- Đo allocation, GC và CPU cùng latency/throughput khi phù hợp.
- Dùng profiler JMH hoặc JFR để xác định bottleneck thực tế.
- Không đặt một vòng lặp hàng triệu iteration bên trong một benchmark nếu điều đó làm sai đơn vị đo hoặc cản trở JMH; benchmark từng operation phù hợp với mục tiêu.

### 15.2. Vì sao hai phiên bản source có thể cho cùng tốc độ?

JIT có thể biến đổi cả hai phiên bản thành cùng một mã máy. Ví dụ, loop `for` và enhanced `for` trên array thường có thể được hạ thành dạng tương tự. Nếu hai cách viết cho cùng kết quả và cùng profile, việc khác cú pháp không bảo đảm khác hiệu năng.

Ngược lại, hai phiên bản source nhìn gần giống nhau có thể tạo mã máy khác nhau nếu một phiên bản làm lộ alias, side effect, virtual call hoặc điều kiện khiến compiler không tối ưu được.

## 16. Ví dụ tổng hợp: gộp hằng và loại bỏ phép tính trong loop

```java
public final class OptimizationDemo {
    static int calculate(int[] values, int multiplier) {
        int result = 0;
        final int factor = 10 * 4;

        for (int i = 0; i < values.length; i++) {
            int unused = values[i] * 100;
            int scaled = values[i] * factor;
            result += scaled * multiplier;
        }

        return result;
    }
}
```

Các cơ hội tối ưu:

1. Constant folding biến `10 * 4` thành `40`.
2. Dead code elimination loại bỏ phép tính `unused` nếu nó không có side effect và không thể ném exception khác biệt ngoài phép đọc mảng vốn vẫn cần cho `scaled`.
3. Loop optimization có thể giữ bounds check cần thiết hoặc loại bỏ một số check sau khi chứng minh chỉ số `i` hợp lệ.
4. JIT có thể đơn giản hóa phép nhân, gộp biểu thức và dùng induction variable cho `i`.
5. Nếu loop đủ nóng và cấu trúc phù hợp, compiler có thể unroll hoặc vector hóa một phần.

Compiler không được xóa việc đọc `values[i]` nếu nó làm thay đổi exception behavior. Trong ví dụ, phép đọc phục vụ `scaled` vẫn cần thiết. Phép đọc thứ hai chỉ có thể được loại bỏ cùng với phép nhân `unused` nếu không có khác biệt quan sát được.

## 17. Bài thực hành

### Bài 1: Dead code elimination

Tạo các phương thức:

```java
static int deadStore(int input) {
    int value = input * 100;
    value = input + 5;
    return value;
}

static int withSideEffect(int input) {
    audit(input);
    return input + 5;
}

static void audit(int input) {
    System.out.println("input=" + input);
}
```

Biên dịch, dùng `javap -c` xem bytecode và giải thích vì sao phép nhân đầu có thể bị loại bỏ trong mã máy, trong khi lời gọi `audit` phải giữ side effect.

### Bài 2: Constant folding và propagation

```java
static int constantExpression(int input) {
    final int factor = 6 * 7;
    return input * factor + 0;
}
```

Xem bytecode bằng `javap -c -v`. Xác định phép nào có thể được javac gộp và phép nào vẫn phụ thuộc `input`. Sau đó chạy workload đủ nóng và xem compilation log.

### Bài 3: Loop invariant code motion

Viết hai phương thức tính tổng có nhân hệ số, một phương thức tính hệ số trong loop và một phương thức tính trước loop. Dùng JMH so sánh. Kiểm tra compiler có thể tự đưa biểu thức ra ngoài loop trong phiên bản đầu hay không.

### Bài 4: Unrolling và bounds check

So sánh loop thường với phiên bản unroll hệ số 4 ở phần 8. Kiểm tra mảng có kích thước chia hết cho 4, không chia hết cho 4, rỗng và chỉ có một phần tử. Đảm bảo hai phương thức luôn trả cùng kết quả trước khi benchmark.

### Bài 5: Deoptimization và profile

Tạo một phương thức có nhánh thường xuyên nhận một kiểu hoặc một giá trị, sau đó thay đổi workload để đường chạy hiếm xuất hiện. Thu `PrintCompilation` hoặc JFR và quan sát compilation/deoptimization event nếu recording hỗ trợ. Giải thích vì sao JVM cần guard và deoptimization để bảo toàn ngữ nghĩa.

## 18. Quy trình điều tra khi tối ưu không như kỳ vọng

1. **Xác định hot path.** Dùng JFR hoặc profiler CPU để tìm phương thức/vòng lặp thực sự chiếm thời gian.
2. **Đọc source và bytecode.** Dùng `javap -c -v` để biết javac đã tạo cấu trúc nào.
3. **Xác nhận JIT compilation.** Dùng `PrintCompilation` hoặc JFR để biết phương thức có được biên dịch không.
4. **Kiểm tra inlining.** Dùng `PrintInlining` hoặc compilation log để xem helper/constructor có được inline.
5. **Tìm giới hạn ngữ nghĩa.** Kiểm tra side effect, exception, volatile, aliasing, overflow và phụ thuộc iteration.
6. **Đo bằng JMH.** Dùng warmup, nhiều fork và dữ liệu đại diện; tiêu thụ kết quả.
7. **Kiểm tra allocation/GC.** Dùng JFR và GC metrics nếu tối ưu có mục tiêu giảm allocation hoặc memory traffic.
8. **Kiểm tra mã máy khi cần.** Dùng assembly/perfasm nếu môi trường hỗ trợ và cần xác nhận unrolling/vectorization.
9. **So sánh trên workload thật.** Xác nhận latency, throughput và CPU; không chỉ dựa vào microbenchmark.
10. **Giữ mã nguồn dễ bảo trì.** Chỉ viết tay unroll, strength reduction hoặc cấu trúc phức tạp khi phép đo cho thấy lợi ích ổn định.

## 19. Những ngộ nhận cần tránh

- **“Compiler xóa mọi dòng code không dùng kết quả.”** Lệnh có side effect hoặc có thể ném exception vẫn phải giữ hành vi.
- **“`final` luôn là compile-time constant.”** Giá trị được tính ở runtime không tự động là constant expression.
- **“Javap cho thấy mã máy cuối cùng.”** `javap` hiển thị bytecode; mã máy JIT cần công cụ khác.
- **“Vòng `for` luôn nhanh hơn enhanced `for`.”** JIT có thể hạ hai dạng array loop thành mã tương đương.
- **“Viết tay unroll luôn nhanh hơn.”** Code size, register pressure và instruction cache có thể làm chậm.
- **“Mọi loop chuẩn đều được vector hóa.”** Vectorization phụ thuộc dữ liệu, aliasing, kiểu phép toán, compiler và CPU.
- **“Bounds check có thể bỏ vì Java đã kiểm tra ở compile time.”** Kiểm tra runtime vẫn cần nếu compiler không chứng minh được chỉ số hợp lệ.
- **“Đưa phép tính ra ngoài loop luôn an toàn.”** Phải giữ exception timing, volatile read, side effect và thứ tự đánh giá.
- **“Deoptimization nghĩa là JIT bị lỗi.”** Đây là cơ chế bình thường để quay lại thực thi đúng khi giả định tối ưu không còn đúng.
- **“Một lần đo nanoTime đủ chứng minh tối ưu.”** Cần warmup, nhiều phép đo và công cụ benchmark phù hợp.

## Ghi nhớ

Dead code elimination loại bỏ phép tính, phép gán hoặc nhánh không ảnh hưởng hành vi quan sát được; side effect, exception, volatile và synchronization giới hạn việc loại bỏ. Constant folding tính trước biểu thức hằng, còn constant propagation lan truyền giá trị đã biết để mở ra cơ hội simplification và DCE. Loop optimization gồm loop invariant code motion, induction variable elimination, strength reduction, unrolling, unswitching, peeling, bounds check elimination và vectorization. Mọi biến đổi phải bảo toàn overflow, floating-point semantics, aliasing, exception và concurrency behavior của Java. `javap` chỉ cho thấy bytecode; hãy kết hợp compilation log, JFR, JMH và khi cần assembly để đánh giá tối ưu JIT thực tế. Khi giả định profile không còn đúng, JVM có thể deoptimize rồi tiếp tục bằng interpreter hoặc mã ít tối ưu hơn.
