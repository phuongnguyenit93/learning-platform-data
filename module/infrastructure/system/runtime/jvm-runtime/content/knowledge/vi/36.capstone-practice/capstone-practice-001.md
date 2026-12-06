# Lần theo một chương trình từ javac, javap đến lời gọi chạy trên JVM

Một chương trình Java đi qua nhiều bước trước khi một lời gọi method thực sự được thực thi. Trình biên dịch javac chuyển source code thành class file chứa bytecode và metadata. Khi chạy, JVM tìm và nạp class, xác minh và liên kết các tham chiếu cần thiết, khởi tạo class khi có active use, rồi thực thi bytecode. Trong quá trình chạy, JVM có thể dùng interpreter, biên dịch một số method thành mã máy bằng JIT compiler và tối ưu dựa trên hành vi thực tế.

Muốn giải thích một lời gọi method, chỉ đọc source code là chưa đủ. Cần biết compiler đã sinh bytecode nào, operand stack và local variables được sử dụng ra sao, instruction nào biểu diễn lời gọi, receiver thực tế có kiểu gì, class loader nào định nghĩa class và runtime chọn implementation nào. Bài thực hành này lần theo một chương trình nhỏ từ javac đến javap, rồi nối bytecode với class loading, method dispatch, interpreter và JIT.

Bài học thuộc phần Thực hành tổng hợp của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

## Mục tiêu

Sau bài học, bạn có thể:

- Biên dịch source Java thành class file bằng javac.
- Dùng javap để xem bytecode, constant pool, method descriptor và class metadata.
- Lần một lời gọi method từ source đến instruction invoke tương ứng.
- Giải thích local variables, operand stack và stack frame ở mức thực hành.
- Phân biệt invokevirtual, invokestatic, invokespecial, invokeinterface và invokedynamic.
- Mô tả đường đi từ launcher qua class loading, linking và initialization đến main.
- Phân biệt bytecode với mã máy và giải thích vai trò interpreter/JIT.
- Quan sát class loading và compilation logs của HotSpot.
- Dùng JFR hoặc các công cụ JVM để bổ sung bằng chứng runtime.
- Tránh nhầm lẫn giữa bytecode instruction, method dispatch và native machine instruction.

## 1. Toàn cảnh: source code đến runtime

Đường đi cơ bản:

~~~text
Source files (.java)
        |
        v
      javac
        |
        v
Class files (.class)
  bytecode + constant pool
  descriptors + attributes
        |
        v
Java launcher
        |
        v
JVM startup
        |
        v
Class loading
        |
        v
Linking
  verification
  preparation
  resolution (có thể lazy)
        |
        v
Class initialization
        |
        v
Invoke main
        |
        v
Bytecode execution
  interpreter / compiled code
        |
        v
JIT compilation và tối ưu runtime
~~~

Các bước có thể đan xen. JVM không nhất thiết resolve mọi symbolic reference ngay khi class được load; một số resolution có thể được trì hoãn đến lúc cần. JIT cũng không biên dịch toàn bộ chương trình ngay trước khi chạy. JVM có thể bắt đầu bằng interpreter hoặc cơ chế thực thi ban đầu, sau đó biên dịch các method nóng.

### 1.1. Vai trò của từng công cụ

| Công cụ | Vai trò | Không làm gì |
|---|---|---|
| javac | Biên dịch source Java thành class files | Không tạo sẵn toàn bộ mã máy tối ưu cho mọi CPU |
| java | Khởi chạy ứng dụng trên JVM | Không chỉ đơn giản chạy file .class như một script |
| javap | Disassemble/hiển thị thông tin class file | Không chạy bytecode |
| jcmd | Gửi diagnostic command đến JVM đang chạy | Không thay thế debugger hoặc profiler mọi trường hợp |
| JFR/JMC | Thu thập và phân tích event runtime | Không tự giải thích toàn bộ logic nghiệp vụ |
| JIT compiler | Biên dịch một số bytecode thành mã máy tại runtime | Không nhất thiết biên dịch mọi method |

### 1.2. Bytecode không phải mã máy

Bytecode là tập instruction trừu tượng của JVM. Class file có thể chạy trên các JVM implementation tương thích ở nhiều kiến trúc CPU khác nhau. JVM implementation chịu trách nhiệm thực thi bytecode, có thể thông qua interpreter hoặc biên dịch sang mã máy.

Mã máy phụ thuộc kiến trúc và runtime environment. Một instruction bytecode không nhất thiết tương ứng một instruction CPU; JIT có thể gộp, bỏ hoặc biến đổi nhiều bytecode thành một chuỗi machine instructions.

## 2. Chuẩn bị lab

Tạo thư mục:

~~~text
jvm-call-trace/
  src/
    lab/
      Greeter.java
      ConsoleGreeter.java
      Calculator.java
      Main.java
  out/
  evidence/
~~~

Dùng một JDK đầy đủ để có javac, java, javap và jcmd. Ghi lại phiên bản:

~~~bash
java -version
javac -version
javap -version
~~~

Nên dùng cùng một JDK distribution cho cả biên dịch và chạy để kết quả dễ đối chiếu. Class file có thể được chạy bởi JVM khác nếu version/class-file compatibility phù hợp, nhưng lab này cố định runtime để giảm biến số.

## 3. Viết chương trình mẫu

Chương trình có interface, implementation, static method, instance method, constructor và lời gọi qua kiểu interface.

### 3.1. Interface Greeter

File src/lab/Greeter.java:

~~~java
package lab;

public interface Greeter {
    String greet(String name);
}
~~~

### 3.2. Implementation ConsoleGreeter

File src/lab/ConsoleGreeter.java:

~~~java
package lab;

public final class ConsoleGreeter implements Greeter {
    private final String prefix;

    public ConsoleGreeter(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public String greet(String name) {
        return prefix + ", " + name;
    }
}
~~~

### 3.3. Calculator

File src/lab/Calculator.java:

~~~java
package lab;

public final class Calculator {
    public static int add(int left, int right) {
        return left + right;
    }

    public int multiply(int left, int right) {
        return left * right;
    }
}
~~~

### 3.4. Main

File src/lab/Main.java:

~~~java
package lab;

public final class Main {
    public static void main(String[] args) {
        Greeter greeter = new ConsoleGreeter("Hello");
        Calculator calculator = new Calculator();

        int sum = Calculator.add(2, 3);
        int product = calculator.multiply(sum, 4);
        String message = greeter.greet("JVM");

        System.out.println(message);
        System.out.println("product = " + product);
    }
}
~~~

Chương trình sẽ in lời chào và kết quả phép nhân. Mục tiêu không phải tối ưu ứng dụng mà là tạo các loại lời gọi method khác nhau để truy vết.

## 4. Biên dịch bằng javac

Từ thư mục jvm-call-trace:

~~~bash
javac -g -d out src/lab/*.java
~~~

Ý nghĩa:

- javac gọi compiler của JDK.
- -g yêu cầu tạo debug information như line number/local variable tables khi compiler hỗ trợ.
- -d out đặt class files vào thư mục out theo package structure.
- Mỗi top-level class/interface trong ví dụ tạo class file tương ứng.

Kiểm tra file:

~~~text
out/
  lab/
    Greeter.class
    ConsoleGreeter.class
    Calculator.class
    Main.class
~~~

### 4.1. javac làm gì?

Ở mức khái quát, javac:

1. Đọc source và xử lý encoding.
2. Phân tích cú pháp.
3. Kiểm tra tên, kiểu, access và các quy tắc ngôn ngữ.
4. Thực hiện phân tích ngữ nghĩa và kiểm tra type.
5. Hạ biểu thức Java thành representation nội bộ.
6. Sinh bytecode và class-file metadata.

Compiler có thể tối ưu ở mức bytecode, nhưng bytecode vẫn là format cho JVM chứ không phải machine code của CPU.

### 4.2. Class-file version

Class file chứa major/minor version. JVM chỉ chạy được class-file version nằm trong phạm vi hỗ trợ của runtime. Dùng javap -verbose để xem version.

Nếu compile bằng JDK mới rồi chạy bằng JRE/JDK cũ hơn, có thể gặp UnsupportedClassVersionError. Dùng tùy chọn --release của javac để biên dịch theo Java platform release mục tiêu khi cần tương thích API và bytecode.

Ví dụ:

~~~bash
javac --release 17 -g -d out src/lab/*.java
~~~

--release kiểm soát language/API target và class-file version theo release đã chọn; nó không làm mọi native dependency hoặc runtime behavior tự động tương thích.

## 5. Xem class file bằng javap

Xem disassembly:

~~~bash
javap -classpath out -c lab.Main
~~~

Xem private members, descriptor, constant pool và attributes:

~~~bash
javap -classpath out -c -p -s -verbose lab.Main
~~~

Các tùy chọn thường dùng:

| Tùy chọn | Nội dung |
|---|---|
| -c | Disassemble bytecode của method |
| -p | Hiển thị cả private members |
| -s | Hiển thị JVM descriptors |
| -v | Hiển thị verbose metadata và constant pool |
| -l | Hiển thị line/local variable tables nếu có |
| -classpath | Chỉ định nơi tìm class files |

### 5.1. Đọc phần header

Trong output verbose, tìm:

- Class/interface name.
- Access flags.
- This class và superclass.
- Interfaces.
- Major/minor version.
- Constant pool.
- Fields và methods.
- Attributes.

Đây là metadata của class file. Nó không phải snapshot của trạng thái object runtime.

### 5.2. Constant pool

Constant pool lưu các hằng số và symbolic references cần cho class file, ví dụ:

- String constants.
- Numeric constants.
- Class references.
- Field references.
- Method references.
- Interface method references.
- Method handles và invokedynamic-related entries.

Một instruction invoke thường tham chiếu đến một entry trong constant pool. JVM dùng symbolic reference đó để tìm class/member phù hợp theo quy tắc resolution và access checking.

## 6. Lần theo main method

Xem bytecode:

~~~bash
javap -classpath out -c -p -s lab.Main
~~~

Output chính xác phụ thuộc JDK/compiler version. Một phần có dạng khái niệm:

~~~text
public static void main(java.lang.String[]);
  descriptor: ([Ljava/lang/String;)V
  Code:
     0: new           #...  // class lab/ConsoleGreeter
     3: dup
     4: ldc           #...  // String Hello
     6: invokespecial #...  // ConsoleGreeter."<init>"
     9: astore_1
    10: new           #...  // class lab/Calculator
    13: dup
    14: invokespecial #...  // Calculator."<init>"
    17: astore_2
    18: iconst_2
    19: iconst_3
    20: invokestatic  #...  // Calculator.add
    23: istore_3
    24: aload_2
    25: iload_3
    26: iconst_4
    27: invokevirtual #...  // Calculator.multiply
    30: istore        ...
~~~

Các chỉ số constant pool có thể khác giữa lần biên dịch. Hãy dùng output thật của lab để đối chiếu.

### 6.1. Descriptor của main

Descriptor:

~~~text
([Ljava/lang/String;)V
~~~

Diễn giải:

- Dấu ngoặc mở/đóng chứa danh sách parameter.
- [ biểu thị array.
- Ljava/lang/String; biểu thị reference type java.lang.String.
- V biểu thị return type void.

Descriptor là format JVM dùng trong class file và linkage; nó khác cách viết method signature trong source Java.

### 6.2. Local variable slots

Trong main là static method, nên slot 0 chứa args. Các biến local tiếp theo được compiler gán slot dựa trên liveness và layout:

- greeter.
- calculator.
- sum.
- product.
- message.

Số slot và cách tái sử dụng slot có thể thay đổi theo compiler. Đừng giả định tên local variable luôn được lưu trong class file; debug table có thể cung cấp tên khi compile với debug information.

### 6.3. Operand stack

Bytecode JVM dùng operand stack để truyền operand giữa các instruction. Ví dụ:

~~~text
iconst_2
iconst_3
invokestatic Calculator.add:(II)I
~~~

Trước invokestatic, stack có hai int values. Instruction gọi method lấy arguments từ operand stack, thực thi method và đẩy return value lên stack nếu method trả giá trị.

Đây là mô hình bytecode. JIT có thể chuyển giá trị sang CPU registers hoặc loại bỏ stack operation trong machine code tối ưu.

## 7. Hiểu các instruction quan trọng

### 7.1. new

new tạo object instance chưa được khởi tạo đầy đủ theo constructor. Instruction này tham chiếu class trong constant pool và có thể yêu cầu class loading/linking/initialization theo quy tắc trước khi object được tạo.

Trong bytecode thường thấy:

~~~text
new lab/ConsoleGreeter
~~~

### 7.2. dup

dup nhân đôi top value trên operand stack. Compiler thường dùng dup trong chuỗi new + invokespecial constructor để giữ reference object sau khi constructor hoàn tất.

### 7.3. invokespecial

invokespecial được dùng cho một số lời gọi đặc biệt, phổ biến:

- Constructor qua method <init>.
- Instance initialization/private method calls theo quy tắc JVM.
- Lời gọi superclass method qua super.

Đừng diễn giải invokespecial đơn giản là mọi method không virtual; hãy xem method reference và quy tắc dispatch của instruction.

### 7.4. invokestatic

invokestatic gọi static method. Không cần receiver object trên operand stack.

Ví dụ:

~~~text
invokestatic lab/Calculator.add:(II)I
~~~

Hai int arguments được lấy từ operand stack và return value int được đẩy trở lại stack.

### 7.5. invokevirtual

invokevirtual thường gọi instance method theo dynamic dispatch dựa trên class thực tế của receiver, tuân theo method resolution/selection rules của JVM.

Ví dụ:

~~~text
invokevirtual lab/Calculator.multiply:(II)I
~~~

Receiver object và arguments nằm trên operand stack. JVM chọn implementation phù hợp theo receiver runtime type và quy tắc method lookup.

### 7.6. invokeinterface

invokeinterface biểu diễn lời gọi method qua interface reference. JVM chọn implementation phù hợp với class thực tế của receiver.

Trong ví dụ:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

Biến có kiểu khai báo Greeter nhưng object thực tế là ConsoleGreeter. Bytecode thường có instruction invokeinterface đến Greeter.greet; implementation chạy là ConsoleGreeter.greet.

### 7.7. invokedynamic

invokedynamic hỗ trợ call site được liên kết thông qua bootstrap method và method handle. Java compiler dùng instruction này cho một số cấu trúc ngôn ngữ như lambda expressions và nhiều trường hợp string concatenation tùy JDK.

invokedynamic không có nghĩa JVM gọi một method có tên động theo cách reflection thông thường. Nó dùng cơ chế linkage call site được mô tả trong class file và bootstrap method.

## 8. Lần theo lời gọi interface

Xem bytecode ConsoleGreeter và Main:

~~~bash
javap -classpath out -c -p lab.ConsoleGreeter
javap -classpath out -c -p lab.Main
~~~

Trong Main:

1. Tạo ConsoleGreeter.
2. Lưu reference vào local variable có kiểu Greeter.
3. Nạp receiver và argument lên operand stack.
4. Gọi interface method bằng invokeinterface.
5. Nhận String return value.

### 8.1. Kiểu khai báo và kiểu runtime

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
~~~

Kiểu khai báo xác định các member mà source code có thể truy cập khi compile. Kiểu runtime của object tham gia vào dynamic dispatch cho virtual/interface calls.

### 8.2. Dispatch không đồng nghĩa JIT inline

invokeinterface mô tả semantics của lời gọi ở bytecode. Khi runtime đã biết receiver profile, JIT có thể tối ưu và inline method nếu các điều kiện phù hợp.

Nếu receiver types thay đổi hoặc assumption không còn đúng, JVM có thể dùng guard, deoptimization hoặc compiled code khác để bảo toàn semantics.

Vì vậy, bytecode vẫn có invokeinterface dù machine code được JIT tạo ra có thể không còn một lời gọi interface trực tiếp.

## 9. Class loading, linking và initialization trước lời gọi

Khi launcher bắt đầu ứng dụng, JVM cần nạp class chứa main và các class liên quan khi execution yêu cầu. Trước khi một method được thực thi, runtime có thể cần load/link các class/member tham chiếu.

### 9.1. Loading

Class loader tìm bytecode và định nghĩa class. Nguồn có thể là directory, JAR, module hoặc custom loader.

### 9.2. Linking

Linking gồm:

- Verification: kiểm tra class file và bytecode hợp lệ theo quy tắc JVM.
- Preparation: tạo static fields và đặt default values.
- Resolution: chuyển symbolic references thành runtime references; có thể lazy.

### 9.3. Initialization

Initialization chạy static field initializers và static blocks trong <clinit>. Nó được kích hoạt bởi active use như tạo instance, gọi static method hoặc đọc/ghi static field không phải compile-time constant.

### 9.4. Constructor không phải class initializer

Constructor <init> chạy cho từng object được tạo. Class initializer <clinit> chạy một lần cho mỗi class identity. Hai thứ này khác nhau:

| Thành phần | Thời điểm | Số lần |
|---|---|---|
| <clinit> | Khi class identity được initialize | Một lần |
| <init> | Khi tạo từng instance | Mỗi lần new hoặc constructor chaining tương ứng |

## 10. Chạy chương trình trên JVM

Từ thư mục lab:

~~~bash
java -cp out lab.Main
~~~

Launcher xác định runtime, tạo JVM process hoặc dùng cơ chế launch phù hợp, thiết lập classpath/module path và yêu cầu JVM gọi main class.

### 10.1. Classpath

-cp hoặc -classpath chỉ định nơi tìm application classes và resources theo class loader tương ứng. Classpath không phải danh sách mọi class đã được nạp; class chỉ được load khi runtime cần hoặc loader chủ động yêu cầu.

~~~bash
java -cp out:lib/example.jar lab.Main
~~~

Trên Windows, path separator thường là dấu chấm phẩy:

~~~powershell
java -cp "out;lib\example.jar" lab.Main
~~~

### 10.2. Main method

Launcher tìm entry point hợp lệ theo quy tắc Java launcher và gọi main. Trong ví dụ:

~~~java
public static void main(String[] args)
~~~

Main là static nên không cần tạo instance Main. JVM truyền String array chứa command-line arguments.

### 10.3. Runtime exceptions

Nếu class không tìm thấy, có thể thấy ClassNotFoundException hoặc NoClassDefFoundError tùy API và thời điểm. Nếu class file không tương thích, có thể thấy UnsupportedClassVersionError. Nếu linkage/access constraints không hợp lệ, có thể thấy các LinkageError cụ thể.

Đọc exception type, cause, class name và loader context. Không gộp mọi lỗi khởi động thành “JVM không tìm thấy class”.

## 11. Interpreter và JIT compiler

Bytecode có thể được thực thi bởi interpreter hoặc mã máy đã biên dịch. Chi tiết phụ thuộc JVM implementation và flags.

### 11.1. Interpreter

Interpreter đọc bytecode instruction và thực thi semantics tương ứng. Đây là đường thực thi linh hoạt, phù hợp khi method chưa đủ nóng để biên dịch.

Interpreter không nhất thiết chuyển mỗi bytecode thành đúng một machine instruction. Implementation có thể dùng template/interpreter dispatch và tối ưu nội bộ.

### 11.2. JIT compiler

JIT quan sát runtime behavior và biên dịch các method/đoạn code được xem là nóng thành machine code. Compilation có thể áp dụng:

- Inlining.
- Constant propagation.
- Dead code elimination.
- Loop optimizations.
- Escape analysis và scalar replacement khi phù hợp.
- Devirtualization dựa trên profiling/assumptions.

JIT tối ưu dựa trên assumptions có thể được guard. Nếu assumption bị phá vỡ, JVM có thể deoptimize để quay lại execution path đúng.

### 11.3. Tiered compilation

HotSpot thường dùng tiered compilation trong nhiều cấu hình server. Code có thể đi qua interpreter và các mức compilation khác nhau, dùng profiling để quyết định tối ưu mạnh hơn.

Không giả định mọi JVM implementation đều có cùng tier hoặc cùng threshold. Xem flags và logs của đúng runtime.

### 11.4. Warmup

Chạy chương trình một lần thường không đủ để đo steady-state performance. JIT cần thời gian thu profile và compile code. Benchmark cần tách:

- Startup latency.
- First invocation latency.
- Warmup period.
- Steady-state throughput/latency.

Nếu mục tiêu là startup, đừng vô tình đưa warmup vào một run nhưng loại khỏi run khác.

## 12. Quan sát class loading và JIT compilation logs

### 12.1. Class loading

Chạy:

~~~bash
java -Xlog:class+load=info -cp out lab.Main
~~~

Log có thể cho biết class được load từ nguồn nào. Tag và mức log có thể khác theo JDK; kiểm tra:

~~~bash
java -Xlog:help
~~~

### 12.2. JIT compilation

Trên HotSpot, có thể dùng:

~~~bash
java -XX:+PrintCompilation -cp out lab.Main
~~~

Hoặc unified logging:

~~~bash
java -Xlog:jit+compilation=debug -cp out lab.Main
~~~

Flag và tag hỗ trợ tùy JDK. Output cho thấy một số compilation event, không phải toàn bộ quyết định tối ưu nội bộ.

### 12.3. Inlining decisions

Một số HotSpot build cung cấp diagnostic flags như PrintInlining, thường cần bật cùng compilation logging và có thể tạo output lớn. Dùng trong lab hoặc môi trường chẩn đoán; không coi flag diagnostic là API ổn định cho ứng dụng.

### 12.4. Phân biệt compilation với execution

Một method xuất hiện trong compilation log không chứng minh mọi lời gọi method đều chạy compiled code ngay từ đầu. Method có thể được thực thi trước khi compile, sau đó dùng compiled version; deoptimization cũng có thể xảy ra.

## 13. Dùng JFR để nối method với runtime

JFR có thể thu thập CPU samples, method profiling, compilation, class loading, GC và thread events tùy JDK/settings.

### 13.1. Bắt recording

~~~bash
java -XX:StartFlightRecording=filename=evidence/run.jfr,settings=profile,dumponexit=true -cp out lab.Main
~~~

Với process đang chạy:

~~~bash
jcmd <pid> JFR.start name=trace settings=profile duration=2m filename=evidence/trace.jfr
~~~

### 13.2. Câu hỏi cần trả lời

- Method nào dùng nhiều CPU?
- Call path nào xuất hiện trong hot samples?
- Method nào được compile trong khoảng đo?
- Có class loading hoặc allocation burst nào không?
- Thread nào thực thi method?
- Có GC pause hoặc blocking event ảnh hưởng lời gọi không?

JFR profile có overhead và event set phụ thuộc JDK/settings. Với benchmark chính xác, giữ settings nhất quán hoặc tách run đo hiệu năng khỏi run chẩn đoán.

### 13.3. JFR không thay javap

javap cho biết compiler đã sinh bytecode gì trong class file. JFR cho biết runtime đã diễn ra thế nào trong một khoảng thời gian. Hai nguồn bổ sung nhau:

- javap: cấu trúc tĩnh và instruction.
- JFR: hành vi động, CPU, compilation, allocation, GC và thread.

## 14. Một lời gọi method từ đầu đến cuối

Xét:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

Có thể lần theo như sau:

1. javac kiểm tra ConsoleGreeter implements Greeter và method greet có signature phù hợp.
2. javac sinh class files và constant pool entries cho class/interface/method references.
3. Bytecode Main tạo ConsoleGreeter bằng new và invokespecial <init>.
4. Reference được lưu vào local variable.
5. Khi gọi greet, bytecode thường nạp receiver và argument lên operand stack.
6. invokeinterface tham chiếu Greeter.greet trong constant pool.
7. JVM resolve symbolic reference và chọn implementation theo receiver runtime type.
8. ConsoleGreeter.greet chạy bằng interpreter hoặc compiled code.
9. String result được đẩy lên operand stack và lưu vào local variable.
10. Nếu method trở nên nóng, JIT có thể compile và inline lời gọi trong các lần chạy sau.

Các bước 7-10 là mô tả semantics/runtime khái quát; JVM có thể tối ưu và biến đổi execution path mà vẫn giữ kết quả quan sát đúng theo đặc tả.

## 15. Thực hành so sánh bytecode với thay đổi source

Thay Main bằng:

~~~java
public static void main(String[] args) {
    Calculator calculator = new Calculator();
    System.out.println(calculator.multiply(2, 3));
}
~~~

Biên dịch lại và xem:

~~~bash
javac -g -d out src/lab/*.java
javap -classpath out -c -p lab.Main
~~~

So sánh với bản trước:

- Số instruction thay đổi.
- Static call còn hay không.
- Có interface dispatch hay không.
- Local variable slots thay đổi ra sao.
- Constant pool entries thay đổi như thế nào.

Không cần giữ nguyên bytecode offsets giữa hai lần compile. Compiler có thể thay đổi instruction sequence khi source thay đổi hoặc JDK/compiler version khác.

## 16. Thực hành thay interface call bằng concrete call

Thay:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

thành:

~~~java
ConsoleGreeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

Biên dịch và disassemble lại.

Compiler có thể sinh invokevirtual thay cho invokeinterface do kiểu khai báo cụ thể. Tuy nhiên, việc đổi kiểu khai báo trong source không phải lúc nào cũng đồng nghĩa machine code nhanh hơn. JIT có thể devirtualize/inlining cả interface call nếu profile cho thấy receiver monomorphic và các điều kiện tối ưu phù hợp.

Đo hiệu năng bằng benchmark có warmup và nhiều lần chạy; không kết luận từ số instruction bytecode đơn thuần.

## 17. Lần theo constructor và class initializer

Xem:

~~~bash
javap -classpath out -c -p lab.ConsoleGreeter
~~~

Constructor thường có:

- aload_0 để nạp this.
- invokespecial gọi constructor superclass.
- putfield để gán instance field.
- return.

Xem một class có static initializer:

~~~java
public class Config {
    static final int LIMIT = 10;
    static final Integer BOXED_LIMIT = 10;

    static {
        System.out.println("Config initialized");
    }
}
~~~

Disassemble:

~~~bash
javap -classpath out -c -p -verbose lab.Config
~~~

Compiler có thể biểu diễn constant variable bằng ConstantValue attribute; field object hoặc static block thường tạo method <clinit>. Đọc constant primitive/String được inline không nhất thiết kích hoạt initialization; đọc BOXED_LIMIT là truy cập static field thực và có thể kích hoạt initialization.

Constructor <init> chạy mỗi lần tạo object, còn <clinit> chạy một lần cho mỗi class identity. Không nhầm hai method này.

## 18. Những giới hạn khi đọc javap

- Bytecode là kết quả compiler, không phải source code gốc.
- Tên local variable có thể không có nếu thiếu debug information.
- Constant pool index không ổn định giữa các lần compile.
- Bytecode instruction không tương ứng một-một với machine instruction.
- javap không cho biết method nào nóng trong workload.
- javap không thể hiện trực tiếp mọi tối ưu JIT đã thực hiện.
- Một method có thể được inline nên không còn call instruction tương ứng trong machine code.
- JIT có thể deoptimize khi assumption không còn đúng.
- Runtime resolution có thể lazy; không phải mọi symbolic reference được resolve ngay lúc load.

Để hiểu đầy đủ, kết hợp class file inspection với runtime logs, JFR, profiler và benchmark.

## 19. Các lỗi thường gặp trong lab

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| javac không tìm thấy symbol | Thiếu source/dependency hoặc package sai | Kiểm tra source path và classpath |
| java không tìm thấy main class | Classpath hoặc tên fully qualified sai | Kiểm tra -cp và package |
| UnsupportedClassVersionError | Class file mới hơn runtime hỗ trợ | So javac/java version và --release |
| NoClassDefFoundError | Dependency thiếu hoặc lỗi linkage | Kiểm tra classpath, loader và cause |
| javap không tìm thấy class | Classpath javap sai | Dùng -classpath đúng thư mục output |
| Không thấy local variable names | Không compile debug info | Biên dịch với -g |
| Không thấy JIT compilation | Chương trình quá ngắn/chưa nóng | Tạo workload lặp lại và xem flags/log |
| Không thấy class load log | Tag/log option không hỗ trợ hoặc class đã nạp trước | Kiểm tra -Xlog:help và process mới |
| Interface call không thấy trong machine code | JIT inline/devirtualize | Phân biệt bytecode với compiled code |

## 20. Mẫu báo cáo truy vết

~~~text
Environment:
  JDK vendor/version/build:
  OS / architecture:
  javac version:
  java version:
  Application classpath:

Build:
  javac command:
  Output class files:
  Class-file major version:

Bytecode:
  Main descriptor:
  Constructor instructions:
  Static call instruction:
  Virtual/interface call instruction:
  Relevant constant pool references:

Runtime:
  Class loading evidence:
  Initialization evidence:
  Interpreter/JIT evidence:
  JFR recording:
  Hot methods / CPU samples:

Interpretation:
  Source expression:
  Bytecode instruction:
  Runtime receiver type:
  Selected implementation:
  Optimization observed:
  Limitations / uncertainty:
~~~

Ghi rõ output thực tế của JDK đang dùng. Nếu một log hoặc event không có, ghi N/A thay vì suy đoán.

## 21. Checklist hoàn thành

- Đã ghi lại JDK và javac version.
- Đã biên dịch source bằng javac.
- Đã xác nhận cấu trúc class files.
- Đã xem Main bằng javap -c -p -s -verbose.
- Đã đọc method descriptor và constant pool references.
- Đã lần new, dup, invokespecial và constructor.
- Đã lần invokestatic và invokevirtual.
- Đã quan sát invokeinterface trong lời gọi qua Greeter.
- Đã phân biệt operand stack với local variable slots.
- Đã giải thích loading, linking và initialization.
- Đã chạy ứng dụng bằng java và kiểm tra output.
- Đã quan sát class loading logs.
- Đã kiểm tra JIT compilation evidence khi workload đủ nóng.
- Đã dùng JFR hoặc runtime telemetry để bổ sung hành vi động.
- Đã phân biệt bytecode với machine code.
- Đã ghi giới hạn của javap và các phép đo.

## Kết luận

Để lần theo một chương trình Java, hãy bắt đầu từ source và javac, sau đó dùng javap để xem class file, descriptor, constant pool và bytecode instructions. Từ instruction, xác định operand stack, local variables, receiver và loại lời gọi. Khi runtime chạy, JVM nạp class, linking các tham chiếu cần thiết, initialize class khi có active use và thực thi bytecode bằng interpreter hoặc compiled code.

Bytecode cho biết semantics mà compiler đã sinh; runtime logs và JFR cho biết JVM đã thực hiện chương trình như thế nào trong workload cụ thể. JIT có thể inline hoặc biến đổi lời gọi, vì vậy không suy ra machine code trực tiếp từ một instruction javap. Kết hợp javac, javap, class loading/compilation logs, JFR và phép đo có kiểm soát sẽ tạo được đường truy vết từ source đến lời gọi thực tế trên JVM.
