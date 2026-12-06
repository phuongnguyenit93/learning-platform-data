# Local variable, operand stack và cách bytecode thao tác dữ liệu

Java source code mô tả dữ liệu bằng biến, biểu thức, câu lệnh và lời gọi phương thức. Khi biên dịch, compiler chuyển các cấu trúc đó thành bytecode được lưu trong class file. Bytecode không thao tác trực tiếp với tên biến trong mã nguồn. Khi một phương thức chạy, JVM tạo một stack frame; frame này có vùng local variable để giữ tham số và biến cục bộ, cùng operand stack để các instruction lấy toán hạng, tính toán và đặt kết quả.

Hiểu hai cấu trúc này giúp đọc bytecode có hệ thống: biết một giá trị được nạp từ đâu, đang nằm ở đâu, instruction nào tiêu thụ nó và kết quả được lưu hoặc trả về như thế nào. Đây là nền tảng để hiểu class file, bytecode verifier, lời gọi phương thức và cách JVM thực thi chương trình trước khi JIT tối ưu mã nóng.

Bài học thuộc chương **Class file và bytecode** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Mô tả vai trò của local variable array và operand stack trong một stack frame.
- Xác định cách tham số, biến cục bộ và tham chiếu được đặt vào local variable slots.
- Theo dõi trạng thái operand stack qua từng bytecode instruction.
- Nhận diện các nhóm instruction dùng để nạp, lưu, tính toán, truy cập field/array, gọi phương thức và trả kết quả.
- Giải thích vai trò của max_locals, max_stack và thông tin debug trong Code attribute.
- Dùng javap để xem bytecode của class file và liên hệ instruction với mã Java tương ứng.

## 1. Một phương thức được thực thi trong stack frame

Mỗi lần một phương thức được gọi, JVM tạo một frame mới cho lần gọi đó. Frame chứa dữ liệu phục vụ quá trình thực thi phương thức, gồm:

1. **Local variable array:** các slot chứa tham số và biến cục bộ.
2. **Operand stack:** vùng ngăn xếp để instruction lấy toán hạng và đẩy kết quả.
3. **Reference tới runtime constant pool của class hiện tại:** phục vụ một số thao tác liên kết động, chẳng hạn phân giải symbol trong lệnh gọi phương thức hoặc truy cập field.

Khi phương thức kết thúc bình thường hoặc ném exception làm unwind stack, frame của lần gọi đó được loại khỏi stack. Mỗi luồng có JVM stack riêng, vì vậy các lần gọi phương thức của các luồng có frame riêng.

### Sơ đồ một frame

~~~text
Phương thức đang chạy
+-------------------------------------------+
| Stack frame                               |
|                                           |
| Local variable array                      |
| +---------------------------------------+ |
| | slot 0: this hoặc tham số đầu tiên     | |
| | slot 1: tham số tiếp theo              | |
| | slot 2: biến cục bộ                    | |
| | ...                                   | |
| +---------------------------------------+ |
|                                           |
| Operand stack                             |
| +---------------------------------------+ |
| | giá trị ở đỉnh stack                  | |
| | giá trị bên dưới                      | |
| | ...                                   | |
| +---------------------------------------+ |
|                                           |
| Runtime constant pool reference           |
+-------------------------------------------+
~~~

Đây là mô hình logic của JVM. Cách JVM implementation bố trí frame trong bộ nhớ vật lý là chi tiết triển khai. Khi đọc bytecode, hãy dùng mô hình local variables và operand stack để suy luận trạng thái của instruction.

## 2. Local variable array: tham số và biến cục bộ

Local variable array là một dãy slot được đánh chỉ số bắt đầu từ 0. Bytecode dùng chỉ số slot để đọc hoặc ghi giá trị; tên biến như **count**, **message** hay **total** không phải thành phần bắt buộc của instruction.

### Slot 0 trong phương thức instance và static

Với phương thức instance, slot 0 chứa tham chiếu tới object hiện tại, tức **this**. Các tham số được đặt tiếp theo theo thứ tự khai báo.

~~~java
class Invoice {
    int calculate(int quantity, int unitPrice) {
        int total = quantity * unitPrice;
        return total;
    }
}
~~~

Với lời gọi **invoice.calculate(3, 100)**, local variable slots có thể được hiểu như sau:

| Slot | Nội dung | Ý nghĩa |
|---:|---|---|
| 0 | tham chiếu tới invoice | this |
| 1 | 3 | quantity |
| 2 | 100 | unitPrice |
| 3 | giá trị tính được | total |

Với phương thức static, không có **this**, vì vậy slot 0 chứa tham số đầu tiên.

~~~java
static int calculate(int quantity, int unitPrice) {
    int total = quantity * unitPrice;
    return total;
}
~~~

Trong phương thức static trên:

| Slot | Nội dung |
|---:|---|
| 0 | quantity |
| 1 | unitPrice |
| 2 | total |

### long và double sử dụng hai slot

Trong mô hình local variable array của JVM, giá trị kiểu **long** và **double** chiếm hai local variable slots liên tiếp. Các kiểu còn lại chiếm một slot. Ví dụ:

~~~java
static double compute(int count, long offset, double factor) {
    double result = count + offset * factor;
    return result;
}
~~~

Bố trí tham số:

| Slot | Nội dung |
|---:|---|
| 0 | count |
| 1 | phần slot đầu của offset |
| 2 | phần slot tiếp theo của offset |
| 3 | phần slot đầu của factor |
| 4 | phần slot tiếp theo của factor |
| 5 | phần slot đầu của result (nếu compiler cấp slot này) |
| 6 | phần slot tiếp theo của result |

Slot thứ hai của **long** hoặc **double** không phải một biến độc lập để chương trình đọc như một giá trị riêng. Hai slot kết hợp biểu diễn một giá trị kiểu category 2 trong mô hình JVM.

Đặc tả JVM cũng quy định các kiểu **boolean**, **byte**, **char** và **short** được xử lý bằng computational type **int** trong nhiều thao tác trên operand stack. Vì vậy, ta thường thấy instruction nhóm **iload**, **istore** và phép toán **i*** cho các giá trị này.

### Slot có thể được tái sử dụng

Hai biến cục bộ có lifetime không chồng lấn có thể dùng chung một slot sau khi biến trước không còn cần thiết. Compiler cũng có thể tối ưu cách bố trí biến dựa trên luồng điều khiển và thông tin kiểu.

Vì vậy, không nên giả định số slot hoặc chỉ số slot luôn khớp một-một với thứ tự khai báo biến trong source code. Hãy đọc bytecode và debug metadata của class file cụ thể.

### max_locals và LocalVariableTable

Trong Code attribute của một phương thức, trường **max_locals** cho biết số local variable slots cần thiết cho phương thức đó, bao gồm các slot dùng cho tham số.

**LocalVariableTable** là thông tin debug tùy chọn, có thể ghi tên biến, descriptor, slot index và khoảng bytecode mà biến có hiệu lực. Bảng này không phải điều kiện để JVM thực thi phương thức. Nếu class file được biên dịch mà không giữ debug information tương ứng, **javap -l** có thể không hiển thị tên biến cục bộ.

## 3. Operand stack: nơi instruction thực hiện phép tính

Operand stack là vùng stack có kỷ luật LIFO (last in, first out). Hầu hết instruction thao tác dữ liệu theo quy tắc:

- Đọc hoặc lấy một hay nhiều giá trị từ đỉnh stack.
- Thực hiện thao tác.
- Đẩy kết quả trở lại stack, hoặc tiêu thụ giá trị mà không tạo kết quả.

Operand stack thuộc về từng frame. Khi một phương thức được gọi, phương thức gọi chuẩn bị receiver và các argument trên operand stack theo thứ tự yêu cầu của instruction invoke. Khi phương thức được gọi kết thúc, giá trị trả về (nếu có) được đặt vào operand stack của frame gọi.

### Ví dụ phép cộng

~~~java
static int add(int left, int right) {
    return left + right;
}
~~~

Bytecode đại diện do javac tạo có dạng:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

Diễn giải:

1. **iload_0** đọc slot 0 và đẩy giá trị left lên operand stack.
2. **iload_1** đọc slot 1 và đẩy right lên trên left.
3. **iadd** lấy hai giá trị ở đỉnh stack, cộng chúng rồi đẩy tổng trở lại.
4. **ireturn** lấy giá trị int ở đỉnh stack và trả về cho nơi gọi.

Trạng thái stack sau từng instruction:

| Instruction vừa chạy | Operand stack (đáy → đỉnh) |
|---|---|
| Bắt đầu | rỗng |
| iload_0 | left |
| iload_1 | left, right |
| iadd | left + right |
| ireturn | frame kết thúc và trả về int |

Operand stack không phải một vùng lưu trữ có tên biến. Nó là vùng trung gian mà instruction sử dụng để chuyển giá trị giữa các bước tính toán.

### Ví dụ phép tính có biến trung gian

~~~java
static int calculate(int base, int factor) {
    int result = base + factor * 2;
    return result;
}
~~~

Một chuỗi bytecode thường gặp:

~~~text
iload_0
iload_1
iconst_2
imul
iadd
istore_2
iload_2
ireturn
~~~

Theo dõi stack:

| Instruction | Thao tác | Operand stack sau instruction |
|---|---|---|
| iload_0 | nạp base | base |
| iload_1 | nạp factor | base, factor |
| iconst_2 | đẩy hằng số 2 | base, factor, 2 |
| imul | nhân hai giá trị trên cùng | base, factor * 2 |
| iadd | cộng hai giá trị trên cùng | base + factor * 2 |
| istore_2 | lấy kết quả và lưu vào slot 2 | rỗng |
| iload_2 | nạp result | result |
| ireturn | trả về result | frame kết thúc |

Trong ví dụ này, giá trị được lưu vào local slot 2 rồi được nạp lại để trả về. Một compiler khác hoặc một phiên bản compiler khác có thể tạo chuỗi instruction tương đương với cách sắp xếp khác, nhưng trạng thái stack tại các điểm điều khiển vẫn phải hợp lệ theo đặc tả JVM.

### max_stack

Trường **max_stack** trong Code attribute cho biết độ sâu tối đa cần thiết của operand stack trong phương thức, tính theo đơn vị stack mà đặc tả quy định. Giá trị này được xác định khi tạo class file.

Trong ví dụ **calculate**, stack đạt độ sâu lớn nhất ở bước sau **iconst_2**, khi có ba giá trị int trên stack. Với các giá trị category 2 như **long** và **double**, cần tính độ sâu theo quy tắc slot của JVM; không nên chỉ đếm số phần tử logic trên stack.

## 4. Các nhóm bytecode instruction thao tác dữ liệu

Tên instruction thường cho biết loại dữ liệu hoặc thao tác. Tiền tố **i**, **l**, **f**, **d** lần lượt liên quan đến computational type int, long, float và double; tiền tố **a** thường dùng cho reference.

### Hằng số và nạp giá trị

| Instruction | Vai trò |
|---|---|
| iconst_0, iconst_1, ... | Đẩy hằng số int nhỏ được mã hóa trực tiếp trong opcode |
| bipush | Đẩy một hằng số byte có dấu mở rộng thành int |
| sipush | Đẩy một hằng số short có dấu mở rộng thành int |
| ldc | Nạp hằng số từ runtime constant pool |
| iload, lload | Nạp int hoặc long từ local variable slot |
| fload, dload | Nạp float hoặc double |
| aload | Nạp reference từ local variable slot |

Một số biến thể như **iload_0**, **iload_1**, **aload_0** mã hóa trực tiếp index nhỏ trong opcode để biểu diễn ngắn gọn hơn. Với index lớn hoặc hằng số lớn hơn, instruction có thể cần toán hạng bổ sung.

### Lưu giá trị

| Instruction | Vai trò |
|---|---|
| istore | Lấy int từ operand stack và ghi vào local variable slot |
| lstore | Lấy long và ghi vào local variable slots |
| fstore | Lấy float và ghi vào slot |
| dstore | Lấy double và ghi vào hai slot |
| astore | Lấy reference và ghi vào slot |

Ví dụ:

~~~java
static int normalize(int input) {
    int value = input;
    value = value + 10;
    return value;
}
~~~

Một chuỗi instruction có thể nạp **input** bằng **iload**, lưu vào slot bằng **istore**, nạp lại bằng **iload**, đẩy hằng số bằng **bipush** hoặc một instruction hằng số thích hợp, thực hiện **iadd**, rồi ghi kết quả lại bằng **istore**.

### Phép toán số học

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| Cộng | iadd, ladd, fadd, dadd | Cộng hai toán hạng |
| Trừ | isub, lsub, fsub, dsub | Trừ |
| Nhân | imul, lmul, fmul, dmul | Nhân |
| Chia | idiv, ldiv, fdiv, ddiv | Chia |
| Chia lấy dư | irem, lrem, frem, drem | Phần dư |
| Đổi dấu | ineg, lneg, fneg, dneg | Đổi dấu toán hạng |
| Dịch bit | ishl, ishr, iushr, lshl, lshr, lushr | Dịch bit trái/phải |
| Logic bit | iand, ior, ixor, land, lor, lxor | AND, OR, XOR |

Ví dụ **iadd** tiêu thụ hai giá trị int trên đỉnh stack và đẩy một giá trị int kết quả. **ladd** làm việc với hai giá trị long. Các phép toán số học nguyên không tự động kiểm tra overflow; hành vi tràn số nguyên theo quy tắc kiểu Java.

Phép chia số nguyên cho 0 có thể ném **ArithmeticException**. Phép chia floating point có quy tắc riêng của IEEE 754, nên không cùng hành vi với phép chia int.

### Chuyển đổi kiểu

Các instruction như **i2l**, **i2f**, **l2i**, **f2d**, **d2i** chuyển đổi giá trị giữa các computational type. Một số chuyển đổi làm mất độ chính xác hoặc cắt phần thập phân.

~~~java
static long convert(int count) {
    long value = count;
    return value;
}
~~~

Bytecode có thể dùng **i2l** để chuyển int sang long trước khi lưu hoặc trả về. Compiler chỉ phát sinh conversion khi ngữ nghĩa kiểu của biểu thức yêu cầu.

### So sánh và nhảy

Các instruction điều khiển luồng đọc giá trị từ operand stack rồi quyết định nhảy tới bytecode offset khác:

- **ifeq**, **ifne**, **iflt**, **ifge**, **ifgt**, **ifle** so sánh một int với 0.
- **if_icmpeq**, **if_icmpne**, **if_icmplt** và các biến thể so sánh hai int.
- **if_acmpeq**, **if_acmpne** so sánh reference theo định danh.
- **goto** chuyển điều khiển vô điều kiện.
- **tableswitch** và **lookupswitch** biểu diễn các nhánh switch.
- **ifnull** và **ifnonnull** kiểm tra reference null.

Ví dụ:

~~~java
static int abs(int value) {
    if (value < 0) {
        return -value;
    }
    return value;
}
~~~

Compiler có thể tạo một instruction điều kiện như **ifge** để nhảy qua nhánh đổi dấu khi giá trị không âm. Operand stack được dùng để cung cấp giá trị kiểm tra; biến **value** vẫn được giữ trong local slot nếu cần sử dụng tiếp.

### Truy cập array

Array được tham chiếu bằng một reference. Các instruction array load/store lấy reference, index và có thể cả giá trị từ operand stack.

| Instruction | Loại phần tử |
|---|---|
| iaload / iastore | int |
| laload / lastore | long |
| faload / fastore | float |
| daload / dastore | double |
| aaload / aastore | reference |
| baload / bastore | byte hoặc boolean |
| caload / castore | char |
| saload / sastore | short |
| arraylength | lấy độ dài array |

Ví dụ:

~~~java
static int readAt(int[] values, int index) {
    return values[index];
}
~~~

Luồng thao tác khái niệm:

1. Nạp reference của **values** lên operand stack.
2. Nạp **index**.
3. **iaload** lấy array reference và index, đọc phần tử int rồi đẩy giá trị lên stack.
4. **ireturn** trả về giá trị đó.

Các lệnh array load/store có thể ném exception nếu reference null hoặc index ngoài phạm vi.

### Truy cập field của object và class

| Instruction | Vai trò |
|---|---|
| getfield | Đọc instance field từ object |
| putfield | Ghi instance field |
| getstatic | Đọc static field |
| putstatic | Ghi static field |

Ví dụ:

~~~java
class Box {
    int value;

    int read() {
        return value;
    }

    void write(int next) {
        value = next;
    }
}
~~~

Trong phương thức instance **read**, **aload_0** có thể nạp **this**; **getfield** dùng object reference để đọc field **value**, rồi đẩy int lên operand stack. Trong **write**, bytecode nạp **this** và tham số **next**, sau đó **putfield** tiêu thụ hai giá trị theo thứ tự mà instruction yêu cầu để ghi field.

Với static field, instruction không cần object receiver. Field được xác định thông qua symbolic reference trong class file và được JVM phân giải khi cần.

### Gọi phương thức

Một số instruction gọi phương thức thường gặp:

| Instruction | Trường hợp điển hình |
|---|---|
| invokestatic | Gọi static method |
| invokevirtual | Gọi instance method theo cơ chế dispatch ảo |
| invokespecial | Gọi constructor, private method hoặc một số lời gọi đặc biệt |
| invokeinterface | Gọi phương thức qua interface |
| invokedynamic | Gọi thông qua cơ chế call site được liên kết động |

Trước instruction invoke, operand stack chứa receiver (nếu có) và các argument theo descriptor của phương thức. Instruction tiêu thụ receiver/arguments; nếu phương thức trả về giá trị, giá trị đó được đẩy vào operand stack của frame gọi.

Ví dụ:

~~~java
static int twice(int value) {
    return value * 2;
}

static int calculate(int input) {
    return twice(input) + 1;
}
~~~

Ở phương thức **calculate**, bytecode nạp **input**, gọi **twice** bằng **invokestatic**, nhận int trả về trên operand stack, đẩy hằng số 1, rồi cộng và trả về kết quả.

Với lời gọi instance, receiver thường được nạp trước các argument. Ví dụ **box.read()** cần reference của **box** trên operand stack trước khi gọi **invokevirtual** hoặc một instruction invoke phù hợp.

### Tạo object và khởi tạo constructor

Một mẫu bytecode thường gặp khi tạo object:

~~~java
Box box = new Box();
~~~

~~~text
new           // tạo object chưa khởi tạo và đẩy reference lên stack
dup           // giữ lại một reference để dùng sau constructor
invokespecial // gọi Box.<init>
astore        // lưu reference đã khởi tạo vào local slot
~~~

**new** tạo object và đưa reference chưa khởi tạo vào operand stack. **dup** sao chép reference trên đỉnh stack. **invokespecial** gọi constructor **<init>**; sau khi khởi tạo, reference còn lại có thể được lưu vào local variable.

Bytecode verifier theo dõi trạng thái đặc biệt của uninitialized reference để bảo đảm constructor được gọi đúng quy tắc trước khi reference được sử dụng như object đã khởi tạo.

### Return

Instruction trả về phụ thuộc kiểu kết quả:

- **ireturn** trả về int computational type.
- **lreturn** trả về long.
- **freturn** trả về float.
- **dreturn** trả về double.
- **areturn** trả về reference.
- **return** kết thúc phương thức void.

Instruction return lấy kết quả (nếu có) khỏi operand stack và hoàn tất frame hiện tại.

## 5. Stack manipulation: sắp xếp giá trị trên operand stack

Một số instruction không tính toán số học mà thay đổi cách bố trí các giá trị trên stack:

- **pop** loại bỏ một giá trị category 1.
- **pop2** loại bỏ một giá trị category 2 hoặc hai giá trị category 1 theo quy tắc.
- **dup**, **dup_x1**, **dup_x2** sao chép và chèn giá trị category 1 vào vị trí được quy định.
- **dup2**, **dup2_x1**, **dup2_x2** thao tác với một giá trị category 2 hoặc hai giá trị category 1 theo dạng stack hợp lệ.
- **swap** đổi chỗ hai giá trị category 1 ở đỉnh stack.

Các instruction này có quy tắc kiểu rất cụ thể. Không thể tùy ý dùng **dup** cho mọi loại giá trị; verifier kiểm tra dạng stack có hợp lệ với instruction hay không.

### Vì sao cần dup?

Khi tạo object, bytecode cần một reference cho lời gọi constructor và một reference khác để tiếp tục sử dụng object sau khi constructor hoàn tất. **dup** giúp giữ lại reference cần thiết.

Compiler cũng có thể dùng các instruction stack manipulation trong biểu thức phức tạp hoặc khi tạo giá trị cho lời gọi phương thức. Khi đọc bytecode, hãy theo dõi stack từ trái sang phải và ghi rõ giá trị nào được nhân đôi, tiêu thụ hoặc giữ lại.

## 6. Descriptor và kiểu dữ liệu trong class file

Bytecode instruction xác định thao tác, còn descriptor cho biết kiểu tham số và kiểu trả về của field hoặc method.

Ví dụ descriptor:

| Java declaration | Descriptor |
|---|---|
| int | I |
| long | J |
| float | F |
| double | D |
| reference tới String | Ljava/lang/String; |
| int[] | [I |
| String[] | [Ljava/lang/String; |
| void method(int, long) | (IJ)V |
| String method() | ()Ljava/lang/String; |

Descriptor phương thức có dạng:

~~~text
(parameter-descriptors)return-descriptor
~~~

Ví dụ:

~~~java
static long sum(int count, long offset) {
    return count + offset;
}
~~~

Descriptor là:

~~~text
(IJ)J
~~~

Nó cho biết phương thức nhận int và long, sau đó trả về long. Descriptor giúp JVM và bytecode verifier kiểm tra lời gọi phương thức, kiểu giá trị trên operand stack và giá trị trả về.

## 7. Bytecode verifier và tính hợp lệ của stack

JVM không chỉ đọc instruction rồi thực thi mù quáng. Quá trình kiểm tra class file xác minh nhiều điều kiện để bytecode hợp lệ. Một phần quan trọng là trạng thái local variables và operand stack tại các điểm trong luồng điều khiển.

Verifier cần kiểm tra, ví dụ:

- Instruction đọc slot phải đọc một giá trị có kiểu tương thích.
- Phép toán int phải nhận các giá trị int phù hợp trên operand stack.
- Lời gọi phương thức phải có receiver và argument tương ứng descriptor.
- Nhánh điều khiển không được hợp nhất các trạng thái stack mâu thuẫn.
- Giá trị trả về phải phù hợp với kiểu trả về của phương thức.
- Reference chưa khởi tạo phải tuân thủ quy tắc trước khi được sử dụng như object đã khởi tạo.

### StackMapTable

Class file có thể chứa thuộc tính **StackMapTable** trong Code attribute. Các stack map frame mô tả trạng thái kiểu của local variables và operand stack tại những điểm nhất định, đặc biệt hữu ích cho việc xác minh luồng điều khiển có nhánh.

Ví dụ, sau một nhánh if/else, verifier cần biết các nhánh hội tụ tại một offset với trạng thái stack tương thích. StackMapTable cung cấp các thông tin kiểu cần thiết theo định dạng class file.

StackMapTable không phải bản ghi giá trị runtime của từng biến. Nó là metadata kiểu phục vụ xác minh bytecode.

### max_stack và max_locals

Code attribute chứa các thông tin như:

- **max_stack**: độ sâu tối đa cần thiết của operand stack.
- **max_locals**: số local variable slots cần thiết.
- **code_length** và mảng bytecode.
- Exception table.
- Các thuộc tính phụ như LineNumberTable, LocalVariableTable hoặc StackMapTable nếu có.

Các giới hạn này giúp JVM biết kích thước frame logic cần thiết và kiểm tra tính hợp lệ của bytecode.

## 8. Đọc bytecode bằng javap

JDK cung cấp công cụ **javap** để disassemble class file. Công cụ này rất hữu ích khi muốn kiểm tra compiler đã chuyển một biểu thức Java thành instruction nào.

### Tạo ví dụ

Lưu file **StackExample.java**:

~~~java
public class StackExample {
    static int calculate(int base, int factor) {
        int result = base + factor * 2;
        return result;
    }

    static int add(int left, int right) {
        return left + right;
    }

    static int readAt(int[] values, int index) {
        return values[index];
    }

    public static void main(String[] args) {
        System.out.println(calculate(10, 3));
    }
}
~~~

Biên dịch:

~~~bash
javac -g StackExample.java
~~~

Tùy chọn **-g** yêu cầu compiler giữ thông tin debug phù hợp như line number và local variable table.

Xem bytecode:

~~~bash
javap -c StackExample
~~~

Xem thêm constant pool, descriptor, Code attribute và stack map:

~~~bash
javap -c -v -l StackExample
~~~

Một đoạn output đại diện cho **calculate** có thể giống:

~~~text
static int calculate(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iconst_2
     3: imul
     4: iadd
     5: istore_2
     6: iload_2
     7: ireturn
~~~

Địa chỉ bytecode (offset) ở cột đầu cho biết vị trí instruction trong mảng code. Các offset này không phải số dòng Java. Compiler hoặc phiên bản JDK khác có thể tạo chuỗi instruction khác nhưng tương đương về ngữ nghĩa.

### Xem max_stack và max_locals

Trong output verbose, tìm phần Code của phương thức:

~~~text
Code:
  stack=3, locals=3, args_size=2
~~~

Ý nghĩa:

- **stack=3** là max_stack.
- **locals=3** là max_locals.
- **args_size=2** là số argument logic của phương thức trong ví dụ static này.

Tên hiển thị có thể khác tùy phiên bản javap. Hãy đối chiếu với các trường trong Code attribute của class file.

### Xem tên biến và line number

Với class đã biên dịch bằng **-g**, có thể xem bảng debug bằng:

~~~bash
javap -c -l StackExample
~~~

**LineNumberTable** ánh xạ bytecode offset về dòng source tương ứng. **LocalVariableTable** có thể cho biết tên biến, descriptor, slot và khoảng hiệu lực. Đây là dữ liệu hỗ trợ debugger và công cụ phân tích; JVM không cần các tên biến source để thực thi instruction.

## 9. Một biểu thức Java đi qua local variables và operand stack

Xét:

~~~java
static int score(int base, int bonus, int multiplier) {
    int adjusted = base + bonus;
    return adjusted * multiplier;
}
~~~

Một cách biên dịch thường gặp:

~~~text
iload_0
iload_1
iadd
istore_3
iload_3
iload_2
imul
ireturn
~~~

Với phương thức static, slot 0, 1, 2 lần lượt chứa **base**, **bonus**, **multiplier**; slot 3 chứa **adjusted**.

Diễn biến:

1. Nạp base.
2. Nạp bonus.
3. Cộng hai giá trị trên stack.
4. Lưu tổng vào slot 3.
5. Nạp adjusted từ slot 3.
6. Nạp multiplier từ slot 2.
7. Nhân hai giá trị.
8. Trả về int.

Điểm cần quan sát là dữ liệu luân chuyển qua hai vùng:

- Local variable array giữ giá trị cần dùng lại giữa các phần của phương thức.
- Operand stack giữ các giá trị trung gian cho instruction kế tiếp.

Nếu một biểu thức có nhiều phép toán lồng nhau, compiler thường nạp các toán hạng lên stack, thực hiện phép toán theo thứ tự, rồi đẩy kết quả lên stack. Nếu kết quả cần giữ qua nhiều instruction, compiler có thể lưu nó vào local variable slot.

## 10. Ngoại lệ và trạng thái operand stack

Code attribute có thể chứa exception table, chỉ định vùng bytecode được bảo vệ và handler tương ứng. Khi exception phù hợp được ném trong vùng được bảo vệ, JVM chuyển điều khiển tới handler.

Tại điểm vào exception handler, operand stack được thiết lập với exception object để handler có thể lưu hoặc xử lý nó. Các giá trị trung gian của biểu thức trước khi exception xảy ra không tiếp tục được dùng như một stack bình thường của luồng trước đó.

Ví dụ:

~~~java
static int divide(int left, int right) {
    try {
        return left / right;
    } catch (ArithmeticException ex) {
        return 0;
    }
}
~~~

Bytecode của phép chia int có thể dùng **idiv**. Nếu divisor bằng 0, exception được ném và luồng điều khiển đi tới handler được mô tả trong exception table. Trong handler, exception reference có mặt trên operand stack để code có thể lưu vào local slot hoặc gọi phương thức xử lý.

Khi đọc bytecode có try/catch, đừng chỉ theo các instruction tuần tự. Hãy kiểm tra exception table và các nhánh tới handler.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Local variable luôn là một object riêng trên heap. | Local slot lưu giá trị hoặc reference; object mà reference trỏ tới có thể nằm trên heap. |
| Tên biến Java xuất hiện trong instruction bytecode. | Instruction chủ yếu dùng index slot, constant pool index và offset; tên biến có thể nằm trong debug metadata. |
| Operand stack là Java thread stack. | Operand stack là một phần logic của từng stack frame; JVM stack chứa các frame của luồng. |
| Mỗi phép tính Java tương ứng một instruction. | Một biểu thức thường được triển khai bằng nhiều instruction nạp, tính toán, lưu và nhảy. |
| long chỉ dùng một local slot. | long và double chiếm hai local variable slots trong mô hình JVM. |
| max_stack là số biến cục bộ. | max_stack là độ sâu tối đa của operand stack; max_locals là số local slots. |
| LocalVariableTable bắt buộc phải có. | Đây là debug metadata tùy chọn; bytecode vẫn thực thi được khi thiếu tên biến. |
| Bytecode luôn giống nhau giữa mọi phiên bản compiler. | Bytecode có thể khác nhưng vẫn tương đương về ngữ nghĩa và tuân thủ đặc tả JVM. |
| javap -c hiển thị mã máy CPU. | javap -c hiển thị JVM bytecode được disassemble, không phải native machine code do JIT sinh ra. |

## 12. Bài tập tự kiểm tra

### Bài 1: Xác định local variable slots

~~~java
static double compute(int count, long offset, double factor) {
    double result = count + offset * factor;
    return result;
}
~~~

**Câu hỏi:** Các tham số bắt đầu ở slot nào? Vì sao slot của **offset** và **factor** chiếm nhiều hơn một vị trí?

**Gợi ý:** Nhớ rằng phương thức static không có **this**; long và double chiếm hai local variable slots.

### Bài 2: Theo dõi operand stack

~~~java
static int calculate(int base, int factor) {
    return base + factor * 2;
}
~~~

**Câu hỏi:** Sau mỗi instruction **iload_0**, **iload_1**, **iconst_2**, **imul** và **iadd**, operand stack chứa những giá trị nào?

**Gợi ý:** Ghi trạng thái từ đáy tới đỉnh stack. **imul** tiêu thụ hai giá trị và đẩy một kết quả.

### Bài 3: Đọc instruction truy cập field

~~~java
class Box {
    int value;

    int read() {
        return value;
    }
}
~~~

**Câu hỏi:** Vì sao bytecode cần nạp **this** trước khi thực hiện **getfield**? Giá trị được đọc đi đâu tiếp theo?

**Gợi ý:** Reference của object là toán hạng để xác định instance field; giá trị field được đẩy lên operand stack.

### Bài 4: Phân biệt load/store và field access

Một phương thức nhận một object **Box**, đọc **box.value**, cộng 1 rồi ghi kết quả lại.

**Câu hỏi:** Instruction nào có thể dùng để nạp reference của box, đọc field, thực hiện phép cộng và ghi field? Hãy giải thích vai trò của local slot và operand stack.

**Gợi ý:** Tìm hiểu **aload**, **getfield**, **iconst_1**, **iadd** và **putfield**.

### Bài 5: Phân tích class file

Biên dịch **StackExample.java** bằng **javac -g**, sau đó chạy **javap -c -v -l StackExample**.

**Câu hỏi:** Tìm **max_stack**, **max_locals**, descriptor của **calculate**, các instruction của phương thức và LocalVariableTable. Điều gì thay đổi nếu biên dịch không giữ debug metadata?

**Gợi ý:** Đối chiếu Code attribute với bảng line number và local variable.

## 13. Ghi nhớ khi đọc bytecode

Khi phân tích một phương thức, hãy đọc theo thứ tự sau:

1. Xem descriptor để biết kiểu tham số và kiểu trả về.
2. Xác định local variable slots, nhớ slot 0 của instance method là **this**.
3. Đọc từng instruction và cập nhật trạng thái operand stack.
4. Với load/store, xác định giá trị đi giữa local slots và operand stack.
5. Với phép toán, ghi rõ số toán hạng bị lấy và kiểu kết quả được đẩy.
6. Với field, array và invoke, xác định các reference/argument mà instruction tiêu thụ.
7. Kiểm tra branch, exception table và StackMapTable khi luồng điều khiển không đi thẳng.
8. Dùng max_stack, max_locals và debug metadata để hiểu cấu trúc Code attribute.

Local variable array cung cấp nơi giữ tham số và biến cục bộ theo slot. Operand stack là nơi bytecode lấy toán hạng, thực hiện phép tính và chuyển kết quả giữa các instruction. Khi nắm được hai cấu trúc này, bạn có thể đọc bytecode từ class file một cách có hệ thống và giải thích cách JVM thực thi biểu thức Java ở mức instruction.
