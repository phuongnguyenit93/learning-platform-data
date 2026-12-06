# Code attribute, bảng ngoại lệ và thông tin phục vụ gỡ lỗi

Trong một file `.class`, bytecode của mỗi phương thức được lưu trong **Code attribute**. Attribute này chứa dãy lệnh mà JVM thực thi, giới hạn stack và biến cục bộ của frame, bảng xử lý ngoại lệ cùng các attribute con như thông tin ánh xạ dòng mã nguồn. Khi chương trình ném exception, JVM dùng bảng ngoại lệ để tìm handler phù hợp. Khi debugger dừng tại một bytecode offset, thông tin dòng và biến cục bộ giúp công cụ liên hệ trạng thái runtime với mã nguồn.

Ba nhóm dữ liệu này phục vụ những mục tiêu khác nhau: bytecode và giới hạn frame phục vụ thực thi; exception table phục vụ chuyển điều khiển khi có exception; debug metadata hỗ trợ quan sát và gỡ lỗi. Hiểu cấu trúc của chúng giúp đọc `javap -v`, phân tích stack trace, hiểu vì sao debugger không hiển thị được tên biến và nhận diện sự khác nhau giữa `Code`, `Exceptions` và `StackMapTable`.

## 1. Attribute trong cấu trúc class file

Class file được tổ chức thành các phần như magic number, phiên bản, constant pool, access flags, thông tin lớp, interfaces, fields, methods và attributes. Nhiều chi tiết mở rộng của class file được biểu diễn dưới dạng attribute.

Mỗi attribute có cấu trúc chung:

```text
attribute_info {
    u2 attribute_name_index;
    u4 attribute_length;
    u1 info[attribute_length];
}
```

- `attribute_name_index` trỏ đến một mục `CONSTANT_Utf8_info` trong constant pool, chứa tên attribute, ví dụ `Code` hoặc `LineNumberTable`.
- `attribute_length` là độ dài phần `info` tính bằng byte; không bao gồm 6 byte header gồm hai trường trên.
- `info` có định dạng riêng theo từng loại attribute.

Attribute có thể xuất hiện ở các vị trí khác nhau. Ví dụ, `Code` nằm trong cấu trúc `method_info`; `LineNumberTable` và `LocalVariableTable` nằm bên trong `Code`; `SourceFile` nằm ở cấp class. Vị trí là một phần của ý nghĩa: không thể tùy ý chuyển một attribute từ cấp method sang cấp class.

Một số attribute là thành phần cần thiết để mô tả mã thực thi hoặc hỗ trợ xác minh bytecode; một số khác chỉ hỗ trợ công cụ. JVM có thể bỏ qua attribute không nhận diện theo quy tắc của JVMS, nhưng điều đó không có nghĩa có thể bỏ tùy ý những dữ liệu mà bytecode hợp lệ cần đến. Ví dụ, `LineNumberTable` có thể vắng mặt mà phương thức vẫn chạy, trong khi Code attribute của một phương thức Java bình thường là nơi chứa chính mã lệnh của phương thức.

## 2. Code attribute nằm ở đâu và chứa gì?

Mỗi phương thức có mã Java cần thực thi thường có một Code attribute. Một phương thức `abstract` hoặc `native` không có bytecode thân phương thức nên không có Code attribute. Với phương thức có code, attribute này chứa bytecode và dữ liệu cần để tạo frame khi gọi phương thức.

Cấu trúc khái quát theo JVMS:

```text
Code_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 max_stack;
    u2 max_locals;
    u4 code_length;
    u1 code[code_length];
    u2 exception_table_length;
    exception_table_item exception_table[exception_table_length];
    u2 attributes_count;
    attribute_info attributes[attributes_count];
}

exception_table_item {
    u2 start_pc;
    u2 end_pc;
    u2 handler_pc;
    u2 catch_type;
}
```

`attribute_name_index` phải trỏ tới tên `Code`. `attribute_length` bao phủ toàn bộ phần sau header của Code attribute, gồm giới hạn frame, bytecode, exception table và các attribute con.

| Trường | Ý nghĩa |
|---|---|
| `max_stack` | Độ sâu tối đa của operand stack trong frame của phương thức, tính theo đơn vị slot. |
| `max_locals` | Số slot trong mảng biến cục bộ của frame. |
| `code_length` | Số byte trong dãy bytecode. |
| `code[]` | Các opcode và operand của phương thức. |
| `exception_table[]` | Các vùng bytecode được bảo vệ và vị trí handler tương ứng. |
| `attributes[]` | Metadata gắn với đoạn code, chẳng hạn line number, local variable và stack map. |

Đối với Code attribute, `code_length` phải lớn hơn 0 và nhỏ hơn 65.536 byte. Các offset trong exception table và những attribute con được tính từ đầu mảng `code[]`, không tính từ đầu file `.class`.

## 3. `max_stack` và `max_locals` liên quan đến frame thế nào?

Khi một phương thức được gọi, JVM tạo frame cho lần gọi đó. Frame có vùng biến cục bộ, operand stack và dữ liệu phục vụ liên kết runtime. `max_stack` và `max_locals` mô tả dung lượng tối đa cần thiết cho hai cấu trúc đầu tiên.

### 3.1 Operand stack và `max_stack`

Bytecode thường lấy toán hạng từ operand stack, thực hiện phép toán rồi đẩy kết quả trở lại stack. Ví dụ, lệnh `iadd` lấy hai giá trị `int` trên đỉnh stack và đẩy tổng lên. `max_stack` cho biết độ sâu tối đa cần có để các lệnh của phương thức thực thi hợp lệ.

Các kiểu `long` và `double` chiếm hai slot trong mô hình operand stack; các kiểu còn lại chiếm một slot. Vì vậy, `max_stack` không đơn giản là số lượng giá trị Java cấp cao nhất cùng tồn tại, mà là số slot theo quy tắc của JVM.

### 3.2 Local variable array và `max_locals`

Các biến cục bộ và tham số phương thức được lưu trong local variable array của frame. Mỗi biến có một chỉ số slot. `long` và `double` chiếm hai slot liên tiếp; các kiểu khác chiếm một slot.

Với phương thức instance, slot 0 thường chứa `this`. Các tham số tiếp theo chiếm slot theo descriptor của phương thức. Với phương thức `static`, không có slot `this`, nên tham số đầu tiên bắt đầu ở slot 0.

Ví dụ:

```java
public class PriceCalculator {
    public int total(int quantity, long unitPrice) {
        int discount = 2;
        return quantity * (int) unitPrice - discount;
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
```

Trong `total`, các slot khái niệm là:

| Slot | Nội dung |
|---:|---|
| 0 | `this` |
| 1 | `quantity` (`int`) |
| 2 và 3 | `unitPrice` (`long`) |
| 4 | `discount` (`int`) |

Do đó, phương thức cần ít nhất 5 local variable slots. Trong `add`, hai tham số `left` và `right` dùng slot 0 và 1, nên cần ít nhất 2 slot. Compiler có thể tái sử dụng slot cho các biến có thời gian sống không giao nhau; số slot không nhất thiết bằng tổng số biến được viết trong mã nguồn.

## 4. Exception table: JVM tìm handler như thế nào?

Exception table nằm bên trong Code attribute. Mỗi entry mô tả một vùng lệnh có thể được bảo vệ, vị trí bắt đầu handler và loại exception mà handler nhận.

| Trường | Ý nghĩa |
|---|---|
| `start_pc` | Bytecode offset bắt đầu vùng được bảo vệ, tính bao gồm. |
| `end_pc` | Bytecode offset kết thúc vùng được bảo vệ, không bao gồm. |
| `handler_pc` | Offset của lệnh đầu tiên trong exception handler. |
| `catch_type` | Index tới `CONSTANT_Class_info` biểu diễn loại exception cần bắt; giá trị 0 biểu thị handler bắt mọi loại exception. |

Khi một lệnh trong vùng `[start_pc, end_pc)` ném exception, JVM tìm entry phù hợp theo thứ tự của exception table. Handler có `catch_type` cụ thể chỉ phù hợp khi exception có kiểu tương thích với lớp được chỉ định. Entry có `catch_type = 0` là handler catch-all, thường được compiler dùng trong một số cách triển khai `finally` hoặc cleanup.

Nếu tìm được handler, JVM chuyển điều khiển đến `handler_pc`. Operand stack tại điểm vào handler chứa đối tượng exception được ném; bytecode handler thường lưu nó vào local variable bằng `astore`. Nếu không có handler phù hợp trong phương thức hiện tại, exception tiếp tục lan truyền lên caller theo cơ chế xử lý exception của JVM.

### 4.1 Ví dụ `try/catch`

Mã nguồn:

```java
public class Divider {
    public static int divide(int left, int right) {
        try {
            return left / right;
        } catch (ArithmeticException ex) {
            return -1;
        }
    }
}
```

Phép chia số nguyên bằng 0 có thể ném `ArithmeticException`. Compiler tạo bytecode cho phép chia và một handler để trả về `-1`. Khi xem bằng `javap`, cấu trúc có thể được trình bày theo dạng minh họa sau (offset và tên nhãn thực tế phụ thuộc compiler):

```text
public static int divide(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: idiv
     3: ireturn
     4: astore_2
     5: iconst_m1
     6: ireturn
  Exception table:
     from    to  target type
         0     3       4   Class java/lang/ArithmeticException
```

Entry này bảo vệ các lệnh từ offset 0 đến trước offset 3. Nếu `idiv` ném `ArithmeticException`, JVM chuyển tới offset 4; handler lưu exception vào slot 2 rồi trả về hằng số `-1`.

Đoạn trên chỉ minh họa ý nghĩa của bảng, không phải cam kết rằng mọi phiên bản `javac` tạo đúng từng offset như vậy. Compiler có thể thay đổi bố trí lệnh, thêm nhãn hoặc tạo bytecode khác nhưng giữ cùng hành vi.

### 4.2 `finally` và catch-all handler

Khối `finally` phải được thực thi trên các đường thoát bình thường và các đường thoát do exception, theo quy tắc của ngôn ngữ. Compiler chuyển yêu cầu này thành bytecode và exception table. Một cách triển khai phổ biến là tạo handler catch-all (`catch_type = 0`) để chạy phần cleanup rồi ném lại exception ban đầu; phần cleanup cũng có thể được đặt ở các đường thoát bình thường.

Ví dụ:

```java
static void process() {
    try {
        doWork();
    } finally {
        releaseTemporaryState();
    }
}
```

Không nên giả định `finally` luôn tương ứng với đúng một entry catch-all hoặc một đoạn bytecode duy nhất. Cấu trúc thực tế phụ thuộc compiler và phiên bản. Hãy đọc bytecode và exception table nếu cần xác định chính xác luồng điều khiển.

### 4.3 `try-with-resources` và suppressed exception

`try-with-resources` được compiler chuyển thành các lời gọi `close()` và logic bảo toàn exception chính. Nếu phần thân ném exception rồi `close()` cũng ném exception, lỗi đóng thường được thêm vào danh sách suppressed exception của lỗi chính bằng `Throwable.addSuppressed()`.

Vì vậy, bytecode của `try-with-resources` có thể dài hơn nhiều so với mã nguồn và có nhiều handler/nhánh cleanup. Khi đọc exception table, cần xem cả bytecode xung quanh handler để hiểu việc đóng tài nguyên và xử lý lỗi được thực hiện ra sao.

## 5. Phân biệt exception table với `Exceptions` attribute

Hai khái niệm có tên gần giống nhau nhưng chức năng khác nhau:

| Thành phần | Vị trí | Chức năng |
|---|---|---|
| Exception table | Bên trong Code attribute | Xác định vùng lệnh và handler để JVM xử lý exception lúc chạy. |
| `Exceptions` attribute | Ở cấp method | Ghi danh sách exception mà phương thức khai báo trong `throws` (thường là checked exception; cũng có thể khai báo unchecked exception). |

Ví dụ:

```java
import java.io.IOException;

public class ConfigReader {
    public static String read() throws IOException {
        throw new IOException("configuration unavailable");
    }
}
```

`throws IOException` có thể được ghi trong `Exceptions` attribute. Nó không tạo ra handler và cũng không tự bắt exception. Nếu thân phương thức không có `try/catch`, exception sẽ lan truyền cho caller. Ngược lại, một phương thức có thể có exception table để bắt `RuntimeException` hoặc exception khác mà không khai báo chúng trong `throws`.

JVM không dùng `Exceptions` attribute để quyết định bắt exception tại runtime theo cách exception table làm. Danh sách này chủ yếu lưu thông tin khai báo phương thức để compiler, reflection và công cụ có thể sử dụng.

## 6. Attribute con phục vụ gỡ lỗi và xác minh

Code attribute có thể chứa nhiều attribute con. Chúng mô tả vị trí dòng mã nguồn, tên biến, generic signature, stack map và các thông tin gắn với lệnh.

| Attribute con | Nội dung | Mục đích |
|---|---|---|
| `LineNumberTable` | Ánh xạ bytecode offset tới số dòng mã nguồn. | Debugger hiển thị dòng hiện tại và stack trace liên hệ với mã nguồn. |
| `LocalVariableTable` | Tên biến, descriptor, slot và khoảng offset biến có hiệu lực. | Debugger hiển thị tên và giá trị biến cục bộ khi metadata có sẵn. |
| `LocalVariableTypeTable` | Generic signature của biến cục bộ. | Công cụ gỡ lỗi có thể hiển thị kiểu generic chi tiết hơn descriptor đã xóa generic. |
| `StackMapTable` | Các stack map frame tại những offset nhất định. | Hỗ trợ bytecode verifier kiểm tra kiểu và trạng thái frame. |
| Runtime visible/invisible type annotations | Annotation gắn với vị trí kiểu trong code. | Công cụ và runtime xử lý annotation theo chính sách visibility tương ứng. |

Không phải tất cả đều là debug metadata. `LineNumberTable` và `LocalVariableTable` chủ yếu hỗ trợ gỡ lỗi; `StackMapTable` liên quan đến xác minh bytecode và tính hợp lệ của class file.

### 6.1 `LineNumberTable`

`LineNumberTable` chứa các cặp `start_pc` và `line_number`. `start_pc` là bytecode offset bắt đầu vùng mà công cụ có thể liên hệ với số dòng tương ứng.

Ví dụ:

```text
LineNumberTable:
  line 5: 0
  line 6: 4
  line 7: 9
```

Khi JVM đang ở offset 6, debugger có thể liên hệ nó với dòng 6, dựa trên entry phù hợp gần nhất trước offset đó. Không phải mỗi opcode đều có một dòng riêng; một dòng mã nguồn có thể tạo ra nhiều lệnh bytecode, và compiler có thể ánh xạ nhiều offset về cùng một dòng.

Nếu class file không có `LineNumberTable`, phương thức vẫn có thể chạy nhưng debugger thường chỉ hiển thị tên phương thức và bytecode offset hoặc vị trí dòng không xác định. Stack trace cũng có thể hiển thị `Unknown Source` khi thiếu thông tin nguồn cần thiết.

### 6.2 `LocalVariableTable`

Mỗi entry của `LocalVariableTable` chứa các trường chính:

```text
local_variable_table_entry {
    u2 start_pc;
    u2 length;
    u2 name_index;
    u2 descriptor_index;
    u2 index;
}
```

- `start_pc` và `length` xác định khoảng bytecode mà biến có hiệu lực.
- `name_index` trỏ đến tên biến trong constant pool.
- `descriptor_index` trỏ đến descriptor mô tả kiểu JVM.
- `index` là slot trong local variable array.

Ví dụ hiển thị từ `javap` có thể trông như sau:

```text
LocalVariableTable:
  Start  Length  Slot  Name       Signature
      0      12     0  quantity   I
      0      12     1  unitPrice  J
      4       8     3  discount   I
```

Descriptor `I` biểu diễn `int`, `J` biểu diễn `long`. Bảng này giúp debugger tìm tên biến cho một slot tại một bytecode offset. Nếu compiler tái sử dụng slot, hai biến khác nhau có thể dùng cùng slot ở các khoảng thời gian khác nhau.

`LocalVariableTable` là metadata tùy chọn. Nếu không được phát ra, JVM vẫn chạy bytecode bình thường; debugger có thể chỉ hiển thị tên như `local1` hoặc slot index, hoặc không hiển thị biến tùy công cụ.

### 6.3 `LocalVariableTypeTable`

Descriptor JVM thường thể hiện kiểu sau khi type erasure. Ví dụ `List<String>` có descriptor `Ljava/util/List;`, không lưu trực tiếp tham số generic `String` trong descriptor.

`LocalVariableTypeTable` có thể cung cấp generic signature cho biến cục bộ:

```text
LocalVariableTypeTable:
  Start  Length  Slot  Name    Signature
      0      20     1  names   Ljava/util/List<Ljava/lang/String;>;
```

Nhờ đó debugger hoặc công cụ phân tích có thể hiển thị kiểu generic phong phú hơn. Attribute này cũng là metadata tùy chọn và không thay đổi cách JVM thực thi lệnh.

### 6.4 `StackMapTable`

`StackMapTable` lưu các stack map frame mô tả trạng thái kiểu của operand stack và local variables tại những bytecode offset nhất định. Bytecode verifier dùng thông tin này để kiểm tra tính nhất quán của kiểu khi điều khiển có nhánh, vòng lặp hoặc handler.

Ví dụ, sau một nhánh `if`, verifier cần biết slot 1 chứa kiểu gì và operand stack có cấu trúc ra sao ở điểm hợp nhất của các đường điều khiển. Stack map frame cung cấp thông tin để xác minh mà không cần phân tích lại mọi đường thực thi theo cách không giới hạn.

`StackMapTable` không phải bảng dòng mã nguồn và không phục vụ trực tiếp việc hiển thị tên biến trong debugger. Class file có thể bị `VerifyError` nếu stack map hoặc bytecode không nhất quán với các quy tắc xác minh.

## 7. Metadata ở cấp class và method liên quan đến debugger

Không phải mọi thông tin hỗ trợ debugger đều nằm trong Code attribute.

| Attribute | Vị trí thường gặp | Công dụng |
|---|---|---|
| `SourceFile` | Cấp class | Lưu tên file nguồn liên quan tới class, thường dùng trong stack trace. |
| `SourceDebugExtension` | Cấp class | Có thể lưu thông tin ánh xạ nguồn mở rộng, ví dụ SMAP cho ngôn ngữ được biên dịch sang JVM bytecode. |
| `MethodParameters` | Cấp method | Lưu tên và cờ của tham số phương thức khi compiler được yêu cầu phát metadata tương ứng. |
| `LineNumberTable` | Bên trong Code | Ánh xạ offset sang dòng nguồn. |
| `LocalVariableTable` | Bên trong Code | Ánh xạ slot và khoảng offset sang tên/descriptor biến cục bộ. |

`MethodParameters` không đồng nghĩa với `LocalVariableTable`. Nếu cần reflection đọc tên tham số, `javac -parameters` yêu cầu compiler ghi thông tin parameter name phù hợp. `-g:vars` lại điều khiển thông tin biến cục bộ phục vụ debug. Hai nhu cầu này khác nhau.

## 8. Tạo và giữ thông tin debug khi biên dịch

Với `javac`, các tùy chọn debug thường dùng là:

```bash
# Sinh đầy đủ thông tin debug
javac -g -d out src/com/example/Divider.java

# Chọn loại thông tin debug
javac -g:source,lines,vars -d out src/com/example/Divider.java

# Không sinh thông tin debug
javac -g:none -d out src/com/example/Divider.java

# Ghi metadata tên tham số để reflection có thể đọc
javac -parameters -d out src/com/example/Divider.java
```

Thông thường, `javac` mặc định sinh thông tin nguồn và số dòng; `-g` yêu cầu đầy đủ thông tin debug gồm local variable; `-g:none` tắt thông tin debug; `-g:source,lines,vars` chọn các nhóm cụ thể. Cấu hình build của IDE hoặc build tool có thể ghi đè lựa chọn này, vì vậy cần kiểm tra file `.class` được tạo ra thay vì chỉ dựa vào cấu hình hiển thị trong IDE.

Khi build production, việc giữ hoặc loại bỏ local variable metadata là quyết định về khả năng gỡ lỗi, kích thước artifact và thông tin có thể lộ ra khi phân tích class file. Xóa debug metadata không làm bytecode trở nên an toàn hơn trước reverse engineering; nó chỉ loại bỏ một phần gợi ý như tên biến và vị trí dòng.

## 9. Đọc Code attribute bằng `javap`

`javap` là công cụ trong JDK để đọc thông tin class file. Một số tùy chọn hữu ích:

| Tùy chọn | Nội dung |
|---|---|
| `-c` | Hiển thị bytecode của phương thức. |
| `-v` hoặc `-verbose` | Hiển thị chi tiết class file, constant pool và các attribute. |
| `-l` | Hiển thị line number và local variable table nếu có. |
| `-p` hoặc `-private` | Hiển thị cả thành viên private. |
| `-s` | Hiển thị internal type signature của field và method. |

Ví dụ:

```bash
javac -g -d out src/com/example/Divider.java
javap -classpath out -p -c -l -v com.example.Divider
```

Kết quả giúp lần lượt quan sát:

1. Constant pool và tên attribute.
2. Descriptor và access flags của method.
3. `Code`, `stack`, `locals` và dãy bytecode.
4. `Exception table` với vùng được bảo vệ, handler và kiểu exception.
5. `LineNumberTable`, `LocalVariableTable` và `StackMapTable` nếu có.

Khi đọc output, cần phân biệt bytecode offset với số dòng nguồn. Offset là vị trí byte trong mảng code; số dòng đến từ `LineNumberTable`. Cũng cần phân biệt slot index với tên biến; tên biến đến từ `LocalVariableTable`, không được suy ra chỉ từ `max_locals`.

## 10. Quy trình điều tra khi debugger thiếu dòng hoặc biến

Khi IDE không hiển thị đúng dòng hoặc biến cục bộ, có thể kiểm tra theo thứ tự:

1. **Xác nhận class file thực tế:** xem class được nạp từ JAR hoặc thư mục nào, tránh phân tích nhầm bản build cũ.
2. **Kiểm tra `LineNumberTable`:** dùng `javap -v -l`; nếu thiếu, build có thể đã loại source/line metadata.
3. **Kiểm tra `LocalVariableTable`:** nếu thiếu, compiler có thể không phát thông tin biến hoặc đã tối ưu/tái sử dụng slot.
4. **Kiểm tra source mapping:** xác minh tên source file, source root và phiên bản mã nguồn có khớp artifact đang chạy không.
5. **Kiểm tra stack frame:** JIT có thể inline hoặc tối ưu mã, khiến trạng thái biến quan sát qua debugger khác trực giác từ mã nguồn. Có thể cần recording hoặc chế độ debug phù hợp.
6. **Kiểm tra bytecode và exception table:** nếu dừng ở handler hoặc dòng không mong đợi, xem offset, nhánh và vùng bảo vệ thực tế.

Khi stack trace hiển thị `Unknown Source`, có thể thiếu `SourceFile` hoặc thông tin dòng cần thiết. Khi hiển thị tên file nhưng không có số dòng, cần kiểm tra `LineNumberTable`. Khi debugger không có tên biến cục bộ, hãy kiểm tra `LocalVariableTable` và cấu hình compiler.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `max_stack` là số biến cục bộ. | Đây là độ sâu tối đa của operand stack tính theo slot. |
| `max_locals` là số biến được khai báo trong source. | Đây là số slot cần cho local variable array; slot có thể được tái sử dụng và `long`/`double` chiếm hai slot. |
| Exception table là danh sách `throws`. | Exception table mô tả handler runtime; `Exceptions` attribute lưu các exception được khai báo trong `throws` (thường là checked exception). |
| Mọi exception đều phải được khai báo trong `Exceptions` attribute. | Runtime exception có thể được ném và xử lý mà không cần khai báo; bytecode handler được mô tả riêng. |
| `LineNumberTable` quyết định cách bytecode chạy. | Nó hỗ trợ ánh xạ offset sang dòng nguồn; thiếu bảng không ngăn phương thức thực thi. |
| `LocalVariableTable` là nơi JVM lưu giá trị biến. | Giá trị biến nằm trong frame; bảng này chỉ ánh xạ tên/descriptor với slot và khoảng offset. |
| `StackMapTable` là metadata debug. | Nó hỗ trợ verifier kiểm tra trạng thái kiểu của frame tại các điểm bytecode. |
| Xóa debug info khiến class không thể bị dịch ngược. | Bytecode và cấu trúc class vẫn tồn tại; chỉ một số metadata hỗ trợ đọc/gỡ lỗi bị loại bỏ. |

## 12. Những điểm cần ghi nhớ

- Code attribute nằm trong method và chứa bytecode, `max_stack`, `max_locals`, exception table cùng các attribute con.
- `max_stack` đo độ sâu operand stack theo slot; `max_locals` đo số slot của local variable array.
- Exception table dùng `[start_pc, end_pc)` để xác định vùng được bảo vệ; `handler_pc` là điểm vào handler và `catch_type = 0` là catch-all.
- Exception table khác `Exceptions` attribute: một cái điều khiển xử lý exception lúc chạy, một cái lưu các exception được khai báo trong `throws` (thường là checked exception).
- `LineNumberTable` ánh xạ bytecode offset tới dòng nguồn; `LocalVariableTable` ánh xạ slot và phạm vi tới tên/descriptor biến.
- `LocalVariableTypeTable` có thể lưu generic signature; `StackMapTable` hỗ trợ bytecode verification và không phải bảng dòng nguồn.
- `SourceFile`, `SourceDebugExtension` và `MethodParameters` là các attribute khác có thể hỗ trợ công cụ và debugger.
- Dùng `javap -v -c -l -p` để đọc bytecode, exception table và metadata; xác minh đúng artifact đang chạy trước khi điều tra lỗi debugger.
