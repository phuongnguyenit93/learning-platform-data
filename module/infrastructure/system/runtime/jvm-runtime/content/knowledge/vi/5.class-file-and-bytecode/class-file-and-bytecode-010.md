# Đọc kết quả javap để đối chiếu mã nguồn với hành vi thực thi

Khi một chương trình Java hoạt động khác với điều ta suy ra từ mã nguồn, bước hữu ích là kiểm tra bytecode trong file `.class`. Công cụ `javap` của JDK giúp đọc cấu trúc class file, chữ ký method, constant pool và các instruction mà compiler đã sinh ra. Nhờ đó, ta có thể lần theo cách JVM thực hiện một phép gọi, truy cập field, rẽ nhánh, xử lý exception hoặc khởi tạo đối tượng.

Trong module runtime JVM, kỹ năng đọc `javap` kết nối mã nguồn với bytecode trước khi đi sâu vào JIT, bộ nhớ và chẩn đoán hiệu năng. Cần nhớ rằng `javap` hiển thị bytecode trong class file; nó không hiển thị mã máy native mà JIT có thể tạo ra khi ứng dụng đang chạy.

## 1. Tạo một class file có thể kiểm tra

Hãy bắt đầu với một ví dụ nhỏ:

~~~java
package com.example;

public class PriceCalculator {
    private static final int VAT_PERCENT = 10;
    private final int basePrice;

    public PriceCalculator(int basePrice) {
        this.basePrice = basePrice;
    }

    public int total() {
        return basePrice + basePrice * VAT_PERCENT / 100;
    }

    public static String label(int price) {
        return "price=" + price;
    }
}
~~~

Biên dịch mã nguồn với JDK 17 và giữ thông tin debug:

~~~shell
javac --release 17 -g -d build/classes src/com/example/PriceCalculator.java
~~~

- `--release 17` biên dịch theo API và mức tương thích của Java 17.
- `-g` yêu cầu sinh thông tin debug như dòng mã nguồn và biến cục bộ.
- `-d build/classes` đặt file `.class` vào thư mục đầu ra.

Sau đó đọc bytecode:

~~~shell
javap -classpath build/classes -c -p -l -s com.example.PriceCalculator
~~~

Các tùy chọn có ý nghĩa:

| Tùy chọn | Kết quả |
|---|---|
| `-classpath` hoặc `-cp` | Chỉ định nơi tìm class cần phân tích |
| `-c` | Hiển thị bytecode trong từng method |
| `-p` hoặc `-private` | Hiển thị cả thành viên private |
| `-l` | Hiển thị thông tin số dòng và biến cục bộ nếu class file có lưu |
| `-s` | Hiển thị descriptor của field và method |
| `-v` hoặc `-verbose` | Hiển thị thông tin chi tiết như phiên bản class file, constant pool và các attribute |

Khi cần hiểu toàn bộ cấu trúc, có thể dùng:

~~~shell
javap -classpath build/classes -c -p -v com.example.PriceCalculator
~~~

Khi chỉ cần xem luồng instruction, `-c -p` thường dễ đọc hơn. Hãy tăng mức chi tiết khi cần xác định descriptor, constant pool, exception table, annotation hoặc metadata.

## 2. Nhận diện cấu trúc output của javap

Một output đầy đủ thường có các phần sau:

1. Tên file nguồn được ghi trong metadata, nếu có.
2. Khai báo class, interface hoặc enum cùng modifier.
3. Phiên bản class file.
4. Constant pool.
5. Field và method cùng descriptor.
6. Nội dung `Code` của method.
7. Các attribute bổ sung như `LineNumberTable`, `LocalVariableTable`, `StackMapTable`, `BootstrapMethods` hoặc bảng exception.

Ví dụ rút gọn:

~~~text
Compiled from "PriceCalculator.java"
public class com.example.PriceCalculator
  minor version: 0
  major version: 61

Constant pool:
   #1 = Methodref          #2.#3
   #2 = Class              #4
   #3 = NameAndType        #5:#6
   #4 = Utf8               java/lang/Object
   #5 = Utf8               <init>
   #6 = Utf8               ()V
   ...

private final int basePrice;
  descriptor: I
  flags: ACC_PRIVATE, ACC_FINAL

public int total();
  descriptor: ()I
  Code:
    stack=3, locals=1, args_size=1
       0: aload_0
       1: getfield      #7
       4: aload_0
       5: getfield      #7
       8: bipush        10
      10: imul
      11: bipush        100
      13: idiv
      14: iadd
      15: ireturn
~~~

Đây là output minh họa đã rút gọn; chỉ số constant pool, offset và cách hiển thị chú thích có thể khác theo compiler và phiên bản JDK. Khi phân tích thực tế, hãy dùng output từ đúng file `.class` đang được triển khai.

### 2.1. Phiên bản class file

Trong output `-v`, dòng `major version` cho biết phiên bản class file. Ví dụ:

| Major version | Phiên bản Java tương ứng |
|---:|---|
| 52 | Java 8 |
| 55 | Java 11 |
| 61 | Java 17 |
| 65 | Java 21 |

Nếu runtime không hỗ trợ phiên bản class file, JVM có thể từ chối nạp class và báo `UnsupportedClassVersionError`. Điều này thường xảy ra khi biên dịch bằng JDK mới hơn nhưng triển khai lên runtime cũ.

Đừng chỉ kiểm tra phiên bản JDK trên máy build. Hãy kiểm tra phiên bản bytecode của artifact và phiên bản runtime thực tế trên máy chạy.

### 2.2. Constant pool

Constant pool là bảng các hằng và tham chiếu mà class file sử dụng. Nó có thể chứa:

- Tên class, interface, field và method.
- Chuỗi literal và giá trị số.
- Descriptor của field và method.
- Symbolic reference tới field, method hoặc class khác.
- Method handle, method type và thông tin phục vụ `invokedynamic`.

Trong disassembly, một instruction có thể tham chiếu constant pool bằng chỉ số như `#7`. Với `-v`, `javap` có thể giải thích chỉ số đó trỏ tới mục nào. Chú thích như `Field basePrice:I` hoặc `Method java/lang/Object."<init>":()V` giúp nối instruction với thành phần được tham chiếu.

Chỉ số `#7` không phải địa chỉ bộ nhớ và cũng không phải số dòng mã nguồn. Đó là chỉ mục trong constant pool của class file hiện tại.

## 3. Đọc descriptor và chữ ký method

Java source dùng tên kiểu dễ đọc như `int`, `String` hoặc `PriceCalculator`. Trong class file, kiểu được biểu diễn bằng descriptor.

### 3.1. Ký hiệu kiểu cơ bản

| Descriptor | Kiểu Java |
|---|---|
| `Z` | `boolean` |
| `B` | `byte` |
| `C` | `char` |
| `S` | `short` |
| `I` | `int` |
| `J` | `long` |
| `F` | `float` |
| `D` | `double` |
| `V` | `void` |
| `Ljava/lang/String;` | `java.lang.String` |
| `[I` | `int[]` |
| `[Ljava/lang/String;` | `String[]` |

Kiểu object được đặt trong `L...;`, với dấu gạch chéo thay cho dấu chấm trong tên package. Mỗi dấu `[` biểu thị một cấp mảng.

### 3.2. Descriptor của method

Descriptor method có dạng:

~~~text
(danh-sách-tham-số)kiểu-trả-về
~~~

Ví dụ:

~~~java
int add(int left, int right)
~~~

có descriptor:

~~~text
(II)I
~~~

Method:

~~~java
String label(int price)
~~~

có descriptor:

~~~text
(I)Ljava/lang/String;
~~~

Constructor không có kiểu trả về trong Java source nhưng descriptor của nó kết thúc bằng `V`, ví dụ:

~~~text
(I)V
~~~

Khi đối chiếu overload, descriptor giúp phân biệt các method cùng tên nhưng khác danh sách kiểu tham số. Tên method riêng lẻ không đủ để xác định lời gọi trong bytecode.

## 4. Hiểu Code attribute: stack, locals và instruction

Mỗi method có bytecode thường chứa attribute `Code`. Output `javap -v` có thể hiển thị:

~~~text
Code:
  stack=3, locals=1, args_size=1
     0: aload_0
     1: getfield #7
     4: ...
~~~

Ba thông tin đầu có ý nghĩa:

- **stack**: độ sâu tối đa của operand stack mà method cần.
- **locals**: số slot trong local variable array.
- **args_size**: số slot dùng cho các tham số theo cách biểu diễn của method, bao gồm `this` đối với instance method.

JVM là máy ảo dựa trên operand stack. Instruction thường lấy toán hạng từ stack, thực hiện phép toán rồi đẩy kết quả trở lại stack.

### 4.1. Local variable slots

Trong instance method, slot 0 thường chứa tham chiếu `this`. Các tham số tiếp theo được đặt ở những slot phù hợp. Trong static method không có `this`, nên tham số đầu tiên bắt đầu từ slot 0.

Ví dụ:

~~~java
public int add(int left, int right) {
    return left + right;
}
~~~

Với instance method này:

| Slot | Giá trị |
|---:|---|
| 0 | `this` |
| 1 | `left` |
| 2 | `right` |

Các kiểu `long` và `double` chiếm hai slot trong local variable array và operand stack theo mô hình JVM. Compiler có thể tái sử dụng slot của biến cục bộ khi phạm vi sống của biến kết thúc.

### 4.2. Operand stack

Với bytecode của method `total()` trong ví dụ, có thể theo dõi stack như sau. Mỗi hàng mô tả stack sau khi instruction hoàn tất; phần tử bên phải là đỉnh stack.

| Instruction | Tác động | Stack sau instruction |
|---|---|---|
| `aload_0` | Đẩy `this` | `[this]` |
| `getfield basePrice` | Lấy field từ object | `[basePrice]` |
| `aload_0` | Đẩy lại `this` | `[basePrice, this]` |
| `getfield basePrice` | Lấy field lần nữa | `[basePrice, basePrice]` |
| `bipush 10` | Đẩy số nguyên 10 | `[basePrice, basePrice, 10]` |
| `imul` | Nhân hai số nguyên trên đỉnh | `[basePrice, basePrice * 10]` |
| `bipush 100` | Đẩy số nguyên 100 | `[basePrice, basePrice * 10, 100]` |
| `idiv` | Chia số nguyên | `[basePrice, basePrice * 10 / 100]` |
| `iadd` | Cộng hai số nguyên | `[basePrice + phần-thuế]` |
| `ireturn` | Trả về int | Stack của method kết thúc |

Cách đọc stack giúp xác định instruction đang tiêu thụ giá trị nào, vì sao một biến được tải nhiều lần và vì sao thứ tự phép toán có thể khác cách trình bày trong mã nguồn.

## 5. Đọc các instruction thường gặp

Không cần học thuộc mọi opcode ngay từ đầu. Hãy nhận diện các nhóm instruction thường xuất hiện khi kiểm tra ứng dụng.

### 5.1. Tải và lưu giá trị

| Instruction | Ý nghĩa |
|---|---|
| `iload`, `iload_0` | Đọc biến cục bộ kiểu int lên stack |
| `lload`, `fload`, `dload` | Đọc biến cục bộ long, float hoặc double |
| `aload` | Đọc tham chiếu object hoặc array |
| `istore`, `astore` | Lưu giá trị trên stack vào local slot |
| `ldc` | Nạp một hằng từ constant pool |
| `bipush`, `sipush` | Đẩy hằng số nguyên nhỏ hoặc vừa lên stack |

Các kiểu nguyên thủy hẹp như byte, short, char và boolean thường được xử lý bằng nhóm instruction integer trên operand stack.

### 5.2. Phép toán và chuyển kiểu

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| Số nguyên | `iadd`, `isub`, `imul`, `idiv` | Cộng, trừ, nhân, chia int |
| Số long | `ladd`, `lmul` | Phép toán long |
| Số thực | `fadd`, `ddiv` | Phép toán float/double |
| So sánh | `if_icmpge`, `ifnull`, `if_acmpeq` | So sánh số nguyên hoặc tham chiếu |
| Chuyển kiểu | `i2l`, `l2i`, `i2d` | Chuyển kiểu số |
| Tạo object | `new` | Tạo đối tượng chưa khởi tạo trên stack |
| Tạo array | `newarray`, `anewarray`, `multianewarray` | Tạo mảng |

Khi đọc phép toán, cần lưu ý kiểu số học của Java. Ví dụ `idiv` thực hiện phép chia số nguyên; phần thập phân bị loại bỏ theo quy tắc chia số nguyên của Java.

### 5.3. Truy cập field

| Instruction | Ý nghĩa |
|---|---|
| `getfield` | Đọc instance field |
| `putfield` | Ghi instance field |
| `getstatic` | Đọc static field |
| `putstatic` | Ghi static field |

Ví dụ constructor:

~~~java
public PriceCalculator(int basePrice) {
    this.basePrice = basePrice;
}
~~~

Bytecode thường có dạng:

~~~text
0: aload_0
1: invokespecial #1  // Object.<init>
4: aload_0
5: iload_1
6: putfield      #7  // basePrice:I
9: return
~~~

- `aload_0` tải tham chiếu `this`.
- `invokespecial` gọi constructor của superclass.
- `iload_1` tải tham số `basePrice`.
- `putfield` ghi giá trị vào field của object.

Constructor Java thường gọi constructor superclass hoặc constructor khác trong cùng class bằng `invokespecial`. Điều này giúp phân biệt quá trình khởi tạo object với việc chỉ cấp phát vùng nhớ.

### 5.4. Gọi method

| Instruction | Trường hợp thường gặp |
|---|---|
| `invokestatic` | Gọi static method |
| `invokevirtual` | Gọi instance method theo cơ chế dispatch động của class |
| `invokeinterface` | Gọi method qua interface |
| `invokespecial` | Gọi constructor, private method hoặc lời gọi superclass đặc biệt |
| `invokedynamic` | Gọi call site được liên kết động qua bootstrap method |

Ví dụ:

~~~java
Math.max(10, 20);        // static method
calculator.total();     // instance method
service.execute();      // có thể là invokeinterface nếu service có kiểu interface
~~~

Đừng kết luận loại dispatch chỉ từ tên method. Hãy xem opcode và symbolic reference trong constant pool. Với `invokevirtual` hoặc `invokeinterface`, implementation cuối cùng có thể được chọn dựa trên kiểu thực tế của receiver lúc chạy.

### 5.5. Rẽ nhánh và vòng lặp

Các cấu trúc `if`, `while`, `for` và toán tử điều kiện được chuyển thành instruction so sánh và nhảy:

| Instruction | Ý nghĩa |
|---|---|
| `ifeq`, `ifne` | Nhảy nếu int bằng 0 hoặc khác 0 |
| `iflt`, `ifge` | Nhảy theo điều kiện nhỏ hơn hoặc lớn hơn/bằng 0 |
| `if_icmplt`, `if_icmpge` | So sánh hai int |
| `ifnull`, `ifnonnull` | Kiểm tra tham chiếu null |
| `goto` | Nhảy vô điều kiện |
| `tableswitch` | Chuyển nhánh theo một dải khóa số nguyên |
| `lookupswitch` | Chuyển nhánh theo các khóa rời rạc |

Ví dụ:

~~~java
if (count > 0) {
    process(count);
} else {
    skip();
}
~~~

Bytecode có thể tải `count`, so sánh với 0, rồi dùng một lệnh nhảy có điều kiện để chọn nhánh. Offset sau opcode chỉ vị trí instruction trong method, không phải số dòng mã nguồn.

## 6. Đối chiếu các cấu trúc Java với bytecode

Mã nguồn là biểu diễn thuận tiện cho người đọc. Compiler có thể biến một cấu trúc thành nhiều instruction hoặc tạo thêm method và metadata.

### 6.1. Constant variable và giá trị được inline

Trong ví dụ, `VAT_PERCENT` là `static final int` được khởi tạo bằng constant expression. Compiler có thể ghi giá trị 10 trực tiếp vào bytecode của method `total()`.

Kết quả là method dùng:

~~~text
bipush 10
~~~

thay vì đọc field bằng `getstatic`. Điều này có nghĩa một lần đọc constant variable có thể không tạo truy cập field lúc runtime. Nếu giá trị hằng được đổi và chỉ một phần module được biên dịch lại, các class client cũ có thể tiếp tục giữ giá trị đã inline. Khi thay đổi constant public trong thư viện, cần xem xét biên dịch lại các client phụ thuộc.

Không phải mọi field `final` đều là constant variable. Field kiểu object, `Integer` hoặc `String` được tạo bằng `new` không đáp ứng định nghĩa constant variable của Java.

### 6.2. Lambda và invokedynamic

Ví dụ:

~~~java
Runnable task = () -> System.out.println("work");
~~~

Với compiler Java hiện đại, lambda thường được biểu diễn qua `invokedynamic` và bootstrap method, thường liên quan đến `LambdaMetafactory`. Compiler có thể sinh một method tổng hợp chứa phần thân lambda.

Khi dùng `javap -v`, hãy tìm:

- Instruction `invokedynamic`.
- Mục `InvokeDynamic` trong constant pool.
- Attribute `BootstrapMethods`.
- Method tổng hợp có tên dạng `lambda$...` nếu compiler sinh ra.

Không nên mong đợi một class riêng cho mọi lambda. Cách biểu diễn là chi tiết triển khai của compiler/runtime và có thể thay đổi giữa các phiên bản.

### 6.3. Nối chuỗi

Ví dụ:

~~~java
String message = "price=" + price;
~~~

Compiler Java hiện đại thường có thể dùng `invokedynamic` với bootstrap method liên quan đến `StringConcatFactory`. Compiler cũ có thể sinh chuỗi lời gọi `StringBuilder`.

Vì vậy, nếu output của hai JDK khác nhau, điều đó không nhất thiết là mã nguồn thay đổi. Hãy kiểm tra phiên bản compiler và tùy chọn biên dịch trước khi so sánh bytecode.

### 6.4. Generic và bridge method

Java generic thường bị type erasure khi biên dịch. Compiler có thể sinh bridge method để duy trì tính đa hình sau khi xóa kiểu generic.

Ví dụ:

~~~java
class Parent<T> {
    T get() {
        return null;
    }
}

class Child extends Parent<String> {
    @Override
    String get() {
        return "child";
    }
}
~~~

Trong class file của Child, compiler có thể tạo thêm một method bridge có descriptor tương ứng với kiểu trả về sau erasure. Dùng `javap -p -v` để tìm các cờ như `ACC_BRIDGE` và `ACC_SYNTHETIC`.

Method tổng hợp không nhất thiết xuất hiện trong mã nguồn, nhưng có thể xuất hiện trong stack trace, reflection hoặc profiler.

### 6.5. try-catch và exception table

Ví dụ:

~~~java
try {
    return readValue();
} catch (IOException e) {
    return fallback();
}
~~~

Bytecode của method có thể chứa một exception table, mô tả vùng instruction được bảo vệ, loại exception cần bắt và vị trí handler. Trong `javap -v`, tìm phần `Exception table`.

Nếu method có `finally`, compiler phải bảo đảm phần dọn dẹp chạy trên cả đường kết thúc bình thường lẫn đường ném exception. Vì vậy, bytecode có thể lặp lại một số instruction cleanup hoặc dùng cấu trúc handler. Đừng tìm một opcode duy nhất tên `finally`; đây là cấu trúc ngôn ngữ được biểu diễn bằng bytecode và exception handling.

Với try-with-resources, bytecode còn thể hiện việc gọi `close()` và cơ chế xử lý suppressed exception khi cả thân try và close cùng ném lỗi.

### 6.6. synchronized

Ví dụ:

~~~java
synchronized (lock) {
    update();
}
~~~

Compiler thường sinh `monitorenter` để lấy monitor và `monitorexit` để giải phóng monitor. Exception handler được dùng để bảo đảm monitor được nhả khi luồng thoát khỏi vùng đồng bộ do exception.

Với synchronized instance method hoặc static method, cơ chế đồng bộ được biểu diễn bằng cờ method như `ACC_SYNCHRONIZED`; không nhất thiết thấy cặp `monitorenter`/`monitorexit` trong thân method.

## 7. Đọc metadata và attribute để hiểu thêm ngữ cảnh

Ngoài instruction, class file chứa metadata quan trọng cho JVM và công cụ chẩn đoán.

| Attribute hoặc metadata | Dùng để làm gì? |
|---|---|
| `SourceFile` | Tên file nguồn được compiler ghi lại |
| `LineNumberTable` | Ánh xạ offset bytecode với dòng nguồn |
| `LocalVariableTable` | Tên, descriptor và phạm vi của biến cục bộ nếu có debug info |
| `StackMapTable` | Frame phục vụ kiểm tra kiểu và xác minh bytecode |
| `Exceptions` | Danh sách exception được khai báo trong chữ ký method |
| `RuntimeVisibleAnnotations` | Annotation cần có mặt ở runtime |
| `Signature` | Generic signature bổ sung thông tin kiểu đã bị erasure |
| `BootstrapMethods` | Dữ liệu bootstrap cho dynamic call site |
| `NestHost`, `NestMembers` | Metadata về nestmate trong Java hiện đại |
| `Record` | Metadata của record class |

Một số metadata chỉ có khi compiler sinh hoặc giữ lại chúng. Ví dụ, nếu không biên dịch với thông tin biến cục bộ, `javap -l` có thể không hiển thị tên biến. Điều này không có nghĩa JVM không có local slot; chỉ là class file không lưu tên và phạm vi biến theo cách debug tool có thể đọc.

## 8. Quy trình đối chiếu mã nguồn với hành vi thực thi

Khi điều tra một method, hãy làm theo trình tự có thể lặp lại:

1. **Xác định đúng artifact:** tìm file JAR hoặc thư mục class mà tiến trình thực sự sử dụng.
2. **Xác nhận phiên bản:** kiểm tra JDK build, runtime và major version của class file.
3. **Tìm đúng class:** dùng package đầy đủ và classpath chính xác.
4. **Đọc chữ ký:** xác định overload bằng descriptor, modifier và kiểu trả về.
5. **Theo luồng instruction:** bắt đầu từ entry point của method, đọc các phép tải/lưu, phép toán, nhánh và lời gọi.
6. **Theo symbolic reference:** dùng `-v` để giải mã constant pool khi chưa rõ field hoặc method được tham chiếu.
7. **Kiểm tra exception và metadata:** xem exception table, line number, stack map và synthetic method.
8. **Đối chiếu runtime:** kiểm tra class loader, classpath và agent nếu bytecode quan sát được không khớp với hành vi tiến trình.

### 8.1. Các lệnh thường dùng

Đọc class trong thư mục build:

~~~shell
javap -classpath build/classes -c -p com.example.PriceCalculator
~~~

Đọc class nằm trong JAR:

~~~shell
javap -classpath service.jar -c -p com.example.ServiceMain
~~~

Hiển thị descriptor và metadata chi tiết:

~~~shell
javap -classpath service.jar -c -p -s -v com.example.ServiceMain
~~~

Chỉ đọc một class đã biết trong thư viện phụ thuộc:

~~~shell
javap -classpath "service.jar;lib/dependency.jar" -c -p com.example.DependencyType
~~~

Dấu phân cách classpath phụ thuộc hệ điều hành: dấu chấm phẩy trên Windows và dấu hai chấm trên Unix-like. Nếu đang chạy trong shell khác, hãy dùng quy tắc quoting và separator tương ứng.

Nếu JAR có nhiều phiên bản class theo cấu trúc multi-release, cần chọn đúng phiên bản để phân tích. `javap` hỗ trợ tùy chọn `--multi-release` trên các JDK phù hợp. Ví dụ:

~~~shell
javap --multi-release 17 -classpath library.jar -c -p com.example.FastPath
~~~

Lệnh này yêu cầu xem biến thể class phù hợp với phiên bản multi-release đã chỉ định, nếu JAR có cung cấp biến thể đó.

## 9. Giới hạn của javap khi điều tra tiến trình đang chạy

Có một điểm rất quan trọng: `javap` phân tích class file mà nó tìm được trên classpath hoặc module path đã chỉ định. Nó không tự động biết class loader nào đã định nghĩa class trong một tiến trình cụ thể.

Trong ứng dụng có nhiều thư viện hoặc plugin, có thể tồn tại nhiều class cùng tên ở các JAR khác nhau. Nếu chọn sai JAR, output vẫn hợp lệ nhưng không mô tả class mà tiến trình đang chạy sử dụng.

Ngoài ra, class có thể bị thay đổi khi nạp bởi Java agent hoặc instrumentation framework. Một framework có thể tạo class động, proxy hoặc bytecode mới trong bộ nhớ mà không có file `.class` tương ứng dễ tìm trên filesystem. Trong trường hợp này, cần xác định class loader và cơ chế instrumentation trước khi kết luận.

`javap -c` cũng không cho biết chính xác mã máy native do JIT tạo ra. JVM có thể biên dịch một method nóng thành native code, inline lời gọi hoặc tối ưu hóa nhờ profile runtime. Để phân tích hành vi JIT, cần kết hợp công cụ và dữ liệu runtime như JFR, log compilation hoặc công cụ profiler phù hợp.

Vì thế, hãy dùng `javap` để trả lời câu hỏi: **class file này mô tả những instruction và metadata nào?** Để trả lời câu hỏi: **tiến trình thực tế đã nạp và thực thi phiên bản nào?**, cần thêm bằng chứng từ class loader, lệnh khởi chạy, agent và công cụ quan sát runtime.

## 10. Ví dụ điều tra: vì sao một field không được đọc lúc runtime?

Giả sử source có:

~~~java
public class Limits {
    public static final int MAX_RETRIES = 3;

    public static int retriesFor(int failures) {
        return Math.min(failures, MAX_RETRIES);
    }
}
~~~

Sau khi biên dịch, dùng:

~~~shell
javap -c -p -v com.example.Limits
~~~

Trong method `retriesFor`, có thể thấy giá trị `3` được nạp trực tiếp bằng instruction đẩy hằng số, rồi truyền cho `Math.min`. Không nhất thiết có `getstatic MAX_RETRIES`.

Cách giải thích:

1. `MAX_RETRIES` là constant variable vì field `final` có kiểu nguyên thủy và được khởi tạo bằng constant expression.
2. Compiler có thể inline giá trị hằng vào bytecode của method.
3. Method không cần đọc field tại runtime để lấy giá trị đó.
4. Do vậy, khi đọc constant variable, không nên kỳ vọng có một lần truy cập static field trong bytecode.

Nếu đổi `MAX_RETRIES` trong thư viện nhưng không biên dịch lại class client đã inline giá trị, client có thể tiếp tục dùng hằng cũ. Khi điều tra, hãy kiểm tra bytecode của cả class khai báo hằng và class sử dụng hằng.

## 11. Những sai lầm thường gặp khi đọc javap

| Nhận định sai | Cách hiểu chính xác |
|---|---|
| Offset bytecode là số dòng Java | Offset là vị trí instruction trong method; dùng LineNumberTable để ánh xạ về dòng nguồn |
| `#7` là địa chỉ bộ nhớ | Đây là chỉ mục constant pool của class file |
| Mỗi dòng Java tương ứng một opcode | Một dòng nguồn có thể sinh nhiều instruction; compiler cũng có thể tạo method tổng hợp |
| Thứ tự instruction giống nguyên văn source | Compiler có thể chọn biểu diễn khác nhưng phải giữ ngữ nghĩa Java |
| `javap -c` hiển thị native code | Nó hiển thị JVM bytecode trong class file |
| Không thấy tên biến nghĩa là không có biến | Class file có thể không lưu LocalVariableTable |
| Một class có tên duy nhất trên toàn ứng dụng | Nhiều class loader có thể định nghĩa class cùng tên thành các kiểu runtime khác nhau |
| Bytecode giống nhau bảo đảm hiệu năng giống nhau | JIT, profile runtime, CPU và môi trường có thể làm hiệu năng khác nhau |

## 12. Ghi nhớ

- Dùng `javap -c` để đọc bytecode, `-p` để xem thành viên private, `-l` để xem thông tin debug và `-v` để đọc class file chi tiết.
- Đọc descriptor để xác định chính xác kiểu tham số, kiểu trả về và overload.
- Theo dõi local slots và operand stack để hiểu instruction tiêu thụ và tạo giá trị như thế nào.
- Dùng constant pool để giải mã tham chiếu field, method, class và dynamic call site.
- Tìm exception table, line number và synthetic/bridge method khi mã nguồn không giải thích đầy đủ output.
- Compiler có thể inline constant variable hoặc biến lambda, string concat, try-with-resources và synchronized thành các cấu trúc bytecode khác nhau.
- Luôn xác nhận đúng artifact và class loader; bytecode trong file không nhất thiết là bytecode cuối cùng mà tiến trình đã nạp.
- `javap` mô tả class file, còn JIT và profiler cung cấp góc nhìn về thực thi native code tại runtime.

Khi một stack trace, hành vi gọi method hoặc phép truy cập field không khớp với suy luận từ mã nguồn, hãy xác định đúng class file rồi đọc descriptor, constant pool và luồng instruction của method liên quan. Đối chiếu theo cách đó giúp giải thích hành vi ở mức JVM bằng bằng chứng cụ thể thay vì chỉ dựa vào hình thức mã Java.

