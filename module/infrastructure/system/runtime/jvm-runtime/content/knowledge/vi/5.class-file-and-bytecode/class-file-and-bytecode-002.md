# Constant pool, tên lớp, trường, phương thức và descriptor

Tệp `.class` không chỉ chứa các lệnh bytecode. Nó còn lưu tên lớp, tên trường, tên phương thức, kiểu dữ liệu, chuỗi hằng và các tham chiếu ký hiệu đến những thành phần khác. Phần lớn thông tin này được tổ chức trong **constant pool** (bảng hằng). Bytecode và nhiều thuộc tính của class file tham chiếu đến các mục trong bảng bằng chỉ số (index).

Khi đọc một class file, cần phân biệt ba thứ thường xuất hiện cạnh nhau:

- **Tên (name):** định danh lớp, trường hoặc phương thức, ví dụ `com/example/Order`, `total`, `calculate`.
- **Descriptor:** biểu diễn kiểu dữ liệu của trường hoặc chữ ký kiểu của phương thức theo cú pháp JVM, ví dụ `J`, `Ljava/lang/String;`, `(ID)Z`.
- **Constant pool entry:** mục lưu tên, descriptor hoặc liên kết đến lớp/trường/phương thức, ví dụ `CONSTANT_Fieldref` hay `CONSTANT_Methodref`.

Ba khái niệm này là nền tảng để hiểu cách JVM liên kết bytecode với lớp và thành viên thực tế. Chúng cũng giúp đọc output của `javap -v`, giải thích lỗi `NoSuchFieldError`, `NoSuchMethodError`, `IncompatibleClassChangeError` và nhiều lỗi liên kết khác.

## 1. Class file lưu những gì?

Class file là định dạng nhị phân có cấu trúc được đặc tả bởi Java Virtual Machine Specification. Một class file thông thường có các phần chính:

1. Magic number `0xCAFEBABE`.
2. Phiên bản class file: minor version và major version.
3. Constant pool.
4. Cờ truy cập và thông tin về lớp hiện tại, lớp cha, interface.
5. Danh sách trường (fields).
6. Danh sách phương thức (methods).
7. Các thuộc tính (attributes) của class, field, method hoặc code.

Sơ đồ rút gọn:

~~~mermaid
flowchart TD
    A["Class file"] --> B["Magic + version"]
    B --> C["Constant pool"]
    C --> D["Access flags + this_class + super_class"]
    D --> E["Interfaces"]
    E --> F["Fields"]
    F --> G["Methods"]
    G --> H["Class attributes"]
    C -. "index được tham chiếu" .-> F
    C -. "index được tham chiếu" .-> G
    C -. "index được tham chiếu" .-> H
~~~

Constant pool đứng trước phần khai báo fields và methods vì các phần sau thường cần tham chiếu đến tên, descriptor, lớp, chuỗi và những hằng khác đã được mô tả trong bảng. Bytecode bên trong thuộc tính `Code` cũng sử dụng các chỉ số constant pool.

Không phải mọi giá trị xuất hiện trong lúc chương trình chạy đều được lưu sẵn trong constant pool. Bảng này chứa các hằng và tham chiếu ký hiệu cần cho class file; giá trị được tính toán từ đầu vào, trạng thái heap hoặc kết quả phương thức vẫn được tạo trong runtime.

## 2. Constant pool là gì?

Constant pool là một bảng các mục có kiểu (typed entries). Mỗi mục bắt đầu bằng một tag xác định cách diễn giải phần dữ liệu tiếp theo. Một mục có thể lưu trực tiếp giá trị số, chuỗi byte hoặc chỉ số tham chiếu đến một mục khác trong cùng bảng.

Ví dụ, một lệnh bytecode gọi phương thức `calculate` có thể tham chiếu đến một mục `CONSTANT_Methodref`. Mục này lại trỏ đến:

- Một `CONSTANT_Class` mô tả lớp sở hữu phương thức.
- Một `CONSTANT_NameAndType` mô tả tên phương thức và descriptor.

`NameAndType` tiếp tục trỏ đến hai mục `CONSTANT_Utf8` lưu tên và descriptor. Nhờ vậy, class file biểu diễn quan hệ bằng các chỉ số thay vì lặp lại toàn bộ chuỗi trong mỗi lệnh.

### 2.1. Chỉ số constant pool

Trường `constant_pool_count` cho biết số lượng vị trí trong bảng, bao gồm vị trí 0 không được sử dụng. Các mục hợp lệ được đánh chỉ số từ 1 đến `constant_pool_count - 1`.

Một điểm đặc biệt: `CONSTANT_Long` và `CONSTANT_Double` chiếm hai vị trí liên tiếp trong bảng. Vị trí thứ hai được dành riêng và không chứa một entry độc lập. Vì vậy, index của các mục sau một hằng long hoặc double có thể nhảy qua một số.

Ví dụ minh họa:

~~~text
constant_pool_count = 8

Index 1: CONSTANT_Utf8       "com/example/Invoice"
Index 2: CONSTANT_Class      name_index = 1
Index 3: CONSTANT_Utf8       "invoiceId"
Index 4: CONSTANT_Utf8       "J"
Index 5: CONSTANT_NameAndType
        name_index = 3
        descriptor_index = 4
Index 6: CONSTANT_Long      9000000000
Index 7: vị trí được dành riêng bởi CONSTANT_Long
~~~

Đây chỉ là ví dụ để hiểu index; một class file thật còn có thể có các entry khác và thứ tự entry không nhất thiết giống ví dụ.

Không được giả định index có ý nghĩa cố định giữa các lần biên dịch. Khi thay đổi mã nguồn hoặc compiler, thứ tự và số lượng entry có thể đổi. Hãy đọc quan hệ tham chiếu trong chính class file đang phân tích.

## 3. Các loại constant pool entry thường gặp

Tag xác định loại entry. Bảng dưới đây tóm tắt những loại quan trọng trong class file hiện đại:

| Entry | Nội dung chính | Vai trò |
|---|---|---|
| `CONSTANT_Utf8` | Chuỗi byte theo Modified UTF-8 | Lưu tên, descriptor, tên thuộc tính và các chuỗi ký hiệu. |
| `CONSTANT_Integer` | Giá trị số nguyên 32 bit | Hằng số nguyên. |
| `CONSTANT_Float` | Giá trị float 32 bit | Hằng số dấu phẩy động. |
| `CONSTANT_Long` | Giá trị số nguyên 64 bit | Hằng long; chiếm hai index. |
| `CONSTANT_Double` | Giá trị double 64 bit | Hằng double; chiếm hai index. |
| `CONSTANT_Class` | `name_index` | Tên lớp, interface hoặc kiểu mảng. |
| `CONSTANT_String` | `string_index` | Hằng chuỗi được tham chiếu từ Utf8. |
| `CONSTANT_Fieldref` | `class_index`, `name_and_type_index` | Tham chiếu ký hiệu đến một field. |
| `CONSTANT_Methodref` | `class_index`, `name_and_type_index` | Tham chiếu ký hiệu đến một phương thức lớp. |
| `CONSTANT_InterfaceMethodref` | `class_index`, `name_and_type_index` | Tham chiếu ký hiệu đến một phương thức interface. |
| `CONSTANT_NameAndType` | `name_index`, `descriptor_index` | Ghép tên thành viên với descriptor. |
| `CONSTANT_MethodHandle` | `reference_kind`, `reference_index` | Mô tả một method handle trỏ đến field hoặc method. |
| `CONSTANT_MethodType` | `descriptor_index` | Mô tả kiểu phương thức. |
| `CONSTANT_Dynamic` | bootstrap index và NameAndType | Hằng được tính toán/liên kết qua bootstrap method. |
| `CONSTANT_InvokeDynamic` | bootstrap index và NameAndType | Call site động, thường dùng cho lambda và string concatenation. |
| `CONSTANT_Module` | `name_index` | Tên module trong class file liên quan đến module. |
| `CONSTANT_Package` | `name_index` | Tên package trong class file liên quan đến module. |

Các tag được định nghĩa bởi đặc tả class file. Một số tag chỉ xuất hiện trong class file của phiên bản Java hỗ trợ tính năng tương ứng; không phải mọi class file đều có đủ tất cả loại entry.

### 3.1. CONSTANT_Utf8

`CONSTANT_Utf8` lưu chuỗi byte dùng cho tên lớp, tên field, tên method, descriptor, tên thuộc tính và nhiều chuỗi ký hiệu khác. Chuỗi được mã hóa theo **Modified UTF-8**, không phải luôn là UTF-8 chuẩn.

Một entry có cấu trúc khái niệm:

~~~text
tag = CONSTANT_Utf8
length = số byte của chuỗi
bytes = nội dung Modified UTF-8
~~~

Độ dài được lưu bằng trường 2 byte. Do đó, giới hạn độ dài của một Utf8 entry được tính theo số byte mã hóa, không phải số ký tự Unicode mà người đọc nhìn thấy.

Tên và descriptor trong class file thường là chuỗi ASCII nên dễ đọc. Nhưng nếu phân tích tên có ký tự đặc biệt hoặc chuỗi Unicode, cần nhớ quy tắc Modified UTF-8 để giải mã đúng.

### 3.2. CONSTANT_Class và tên nội bộ

`CONSTANT_Class` chứa một `name_index` trỏ đến `CONSTANT_Utf8`. Entry này mô tả một lớp hoặc interface. Với kiểu tham chiếu thông thường, tên được lưu theo dạng internal name, dùng dấu gạch chéo `/` để phân tách package:

| Dạng thường thấy trong Java | Internal name trong class file |
|---|---|
| `java.lang.String` | `java/lang/String` |
| `com.example.OrderService` | `com/example/OrderService` |
| `java.util.Map.Entry` | `java/util/Map$Entry` |

Lớp lồng nhau thường có dấu `$` trong binary name. Tên hiển thị có dấu chấm trong cú pháp Java không phải lúc nào cũng là tên được ghi trực tiếp trong constant pool.

Với kiểu mảng, tên trong `CONSTANT_Class` có thể là array descriptor, ví dụ `[I` cho `int[]` hoặc `[Ljava/lang/String;` cho `String[]`.

### 3.3. CONSTANT_String và hằng chuỗi

`CONSTANT_String` trỏ đến một `CONSTANT_Utf8` chứa nội dung chuỗi. Lệnh bytecode như `ldc` có thể dùng index của `CONSTANT_String` để nạp hằng chuỗi vào operand stack.

Entry `CONSTANT_String` không phải là toàn bộ biểu diễn runtime của một đối tượng `java.lang.String`. Nó là dữ liệu class file mà JVM dùng để tạo hoặc truy cập hằng chuỗi theo quy tắc runtime.

### 3.4. CONSTANT_Fieldref, Methodref và InterfaceMethodref

Ba entry này mô tả tham chiếu đến thành viên:

- `CONSTANT_Fieldref`: tham chiếu một trường.
- `CONSTANT_Methodref`: tham chiếu một phương thức lớp hoặc phương thức khởi tạo.
- `CONSTANT_InterfaceMethodref`: tham chiếu một phương thức interface.

Cả ba entry đều có hai chỉ số:

- `class_index`: trỏ đến `CONSTANT_Class` xác định lớp/interface sở hữu thành viên.
- `name_and_type_index`: trỏ đến `CONSTANT_NameAndType` mô tả tên và descriptor.

Ví dụ quan hệ tham chiếu:

~~~text
CONSTANT_Methodref #18
  class_index = #7
  name_and_type_index = #24

CONSTANT_Class #7
  name_index = #8
  Utf8 #8 = "com/example/Order"

CONSTANT_NameAndType #24
  name_index = #25
  descriptor_index = #26
  Utf8 #25 = "calculateTotal"
  Utf8 #26 = "(I)J"
~~~

Có thể đọc entry trên thành: phương thức `calculateTotal` của lớp `com.example.Order`, nhận một `int` và trả về `long`.

Đây là **symbolic reference** (tham chiếu ký hiệu). Nó chưa phải địa chỉ máy của phương thức hoặc offset cố định trong đối tượng. JVM sẽ phân giải tham chiếu theo quy tắc nạp lớp và liên kết khi cần.

### 3.5. NameAndType

`CONSTANT_NameAndType` ghép hai thông tin:

- `name_index`: tên field hoặc method.
- `descriptor_index`: descriptor tương ứng.

Tên phương thức riêng lẻ không đủ xác định một overload. Ví dụ, một lớp có thể có:

~~~java
void setValue(int value)
void setValue(String value)
~~~

Hai phương thức có cùng tên `setValue`, nhưng descriptor khác nhau:

~~~text
(I)V
(Ljava/lang/String;)V
~~~

Vì vậy, NameAndType phân biệt thành viên bằng cặp tên và descriptor.

### 3.6. MethodHandle, MethodType và InvokeDynamic

`CONSTANT_MethodHandle` biểu diễn một handle đến field hoặc method cùng loại tham chiếu. `CONSTANT_MethodType` biểu diễn descriptor của phương thức. Những entry này được sử dụng trong cơ chế method handle và lời gọi động.

`CONSTANT_InvokeDynamic` kết hợp một bootstrap method với một NameAndType để mô tả call site được liên kết động. Lambda expression và một số cách nối chuỗi hiện đại có thể tạo ra bytecode dùng `invokedynamic`.

Class file có thuộc tính `BootstrapMethods` ở cấp class để mô tả bootstrap method và các đối số bootstrap. JVM dùng thông tin này khi liên kết call site. Vì vậy, khi đọc một entry `InvokeDynamic`, cần lần theo bootstrap method tương ứng thay vì chỉ nhìn tên method trong NameAndType.

`CONSTANT_Dynamic` cũng dùng cơ chế bootstrap để tạo một hằng động. Khác với `InvokeDynamic` mô tả call site, `Dynamic` mô tả một giá trị hằng được phân giải theo cơ chế liên kết động.

## 4. Tên lớp: internal name và binary name

Trong mã nguồn Java, lập trình viên viết tên lớp bằng dấu chấm:

~~~java
package com.example.billing;

public class InvoiceService {
}
~~~

Tên đầy đủ trong Java là `com.example.billing.InvoiceService`. Trong constant pool, `CONSTANT_Class` thường trỏ đến Utf8 chứa internal name:

~~~text
com/example/billing/InvoiceService
~~~

Một số quy tắc khi đọc:

- Dấu `/` phân tách package trong internal name.
- Lớp lồng nhau thường có dấu `$` trong tên nhị phân.
- Kiểu mảng được biểu diễn bằng array descriptor, không phải tên lớp thông thường.
- `module-info` là lớp đặc biệt liên quan đến mô tả module; class file module có thể chứa entry `CONSTANT_Module` và `CONSTANT_Package`.

Không nhầm internal name với đường dẫn tệp. Hai khái niệm thường có quan hệ gần nhau trong class path, nhưng class loader có thể nạp lớp từ JAR, module image, mạng hoặc nguồn tùy chỉnh.

## 5. Tên field và descriptor của field

Một field trong class file có các thông tin như access flags, name index, descriptor index và danh sách attributes.

Ví dụ:

~~~java
public class Account {
    private long accountId;
    public String owner;
    public static final int MAX_RETRY = 3;
}
~~~

Các descriptor tương ứng:

| Field | Descriptor | Ý nghĩa |
|---|---|---|
| `accountId` | `J` | `long` |
| `owner` | `Ljava/lang/String;` | Tham chiếu đến `java.lang.String` |
| `MAX_RETRY` | `I` | `int` |

Descriptor của field chỉ mô tả kiểu của field, không chứa tên field. Tên nằm trong một Utf8 entry khác và được ghép với descriptor qua `CONSTANT_NameAndType` khi cần tham chiếu.

Nếu field là hằng số compile-time phù hợp, compiler có thể ghi giá trị trong attribute `ConstantValue`. Attribute này không phải descriptor và cũng không phải một loại NameAndType; nó là một thuộc tính của field trỏ đến entry hằng thích hợp trong constant pool.

## 6. Cú pháp field descriptor

Descriptor của field có cú pháp ngắn, được tạo từ ký hiệu kiểu:

| Kiểu Java | Descriptor |
|---|---|
| `boolean` | `Z` |
| `byte` | `B` |
| `char` | `C` |
| `short` | `S` |
| `int` | `I` |
| `long` | `J` |
| `float` | `F` |
| `double` | `D` |
| `void` | `V` (chỉ dùng ở vị trí kiểu trả về của method descriptor) |
| Kiểu tham chiếu | `Linternal/name;` |
| Mảng | `[` theo sau bởi descriptor của kiểu phần tử |

Ví dụ:

~~~text
Ljava/lang/String;       String
Ljava/util/List;         List
Lcom/example/Order;      com.example.Order
[I                       int[]
[[D                      double[][]
[Ljava/lang/String;      String[]
[[Ljava/lang/Long;       Long[][]
~~~

Mỗi cấp mảng thêm một dấu `[`. Kiểu tham chiếu bắt đầu bằng `L`, dùng internal name và kết thúc bằng dấu chấm phẩy `;`.

Không có descriptor field hợp lệ cho `void`. Descriptor `V` chỉ dùng làm kiểu trả về của phương thức không trả giá trị.

## 7. Tên method và method descriptor

Một method trong class file có:

- Access flags, ví dụ `public`, `private`, `static`, `abstract`.
- `name_index` trỏ đến Utf8 chứa tên phương thức.
- `descriptor_index` trỏ đến Utf8 chứa method descriptor.
- Các attributes như `Code`, `Exceptions`, `Signature`, `RuntimeVisibleAnnotations`.

Ví dụ:

~~~java
public class Converter {
    public long parseAndScale(String text, int factor) {
        return Long.parseLong(text) * factor;
    }
}
~~~

Method descriptor:

~~~text
(Ljava/lang/String;I)J
~~~

Cấu trúc tổng quát:

~~~text
(parameter-descriptor*)return-descriptor
~~~

Nghĩa là:

1. Dấu ngoặc mở `(`.
2. Descriptor của từng tham số, nối liên tiếp theo thứ tự khai báo.
3. Dấu ngoặc đóng `)`.
4. Descriptor của kiểu trả về.

Ví dụ:

| Chữ ký Java | Method descriptor |
|---|---|
| `void run()` | `()V` |
| `int add(int a, int b)` | `(II)I` |
| `String find(long id)` | `(J)Ljava/lang/String;` |
| `boolean check(String s, int n)` | `(Ljava/lang/String;I)Z` |
| `void accept(String[] values)` | `([Ljava/lang/String;)V` |
| `double convert(int[] values, double rate)` | `([ID)D` |

### 7.1. Descriptor không chứa tên tham số

Tên tham số như `text`, `factor` hoặc `values` không nằm trong method descriptor. Chúng có thể xuất hiện trong attribute `MethodParameters` hoặc `LocalVariableTable` nếu compiler tạo thông tin tương ứng.

Vì vậy, khi xem `javap -v`, phần descriptor trả lời câu hỏi về kiểu tham số và kiểu trả về; phần `MethodParameters` hoặc `LocalVariableTable` mới có thể cung cấp tên tham số.

### 7.2. Descriptor không chứa generic type

Generic type bị type erasure trong descriptor. Ví dụ:

~~~java
public List<String> names()
public List<Integer> ids()
~~~

Cả hai phương thức đều có descriptor:

~~~text
()Ljava/util/List;
~~~

Thông tin generic có thể được lưu trong attribute `Signature`, nhưng `Signature` không thay thế descriptor dùng cho liên kết bytecode. Đây là lý do hai phương thức không thể overload chỉ dựa vào khác biệt generic argument sau type erasure.

### 7.3. Method name đặc biệt

Hai tên đặc biệt thường gặp:

- `<init>`: phương thức khởi tạo đối tượng (constructor). Descriptor có kiểu trả về `V`, ví dụ `()V` hoặc `(Ljava/lang/String;)V`.
- `<clinit>`: phương thức khởi tạo lớp, được JVM dùng cho khởi tạo static. Descriptor luôn là `()V`.

Trong mã nguồn Java, constructor không khai báo kiểu trả về và có tên giống lớp. Trong class file, constructor được biểu diễn bằng tên đặc biệt `<init>`. Phương thức `<clinit>` do compiler tạo từ các initializer tĩnh và static block; lập trình viên không khai báo trực tiếp phương thức này.

## 8. Descriptor, signature và exception attribute khác nhau thế nào?

Các thông tin sau có mục đích khác nhau:

| Thành phần | Mô tả |
|---|---|
| Field descriptor | Kiểu JVM của field. |
| Method descriptor | Kiểu tham số và kiểu trả về của method. |
| `Signature` attribute | Thông tin generic bổ sung sau type erasure. |
| `Exceptions` attribute | Danh sách checked exception được khai báo trong source-level method. |
| `MethodParameters` attribute | Tên và cờ của tham số nếu compiler lưu lại. |
| `LocalVariableTable` | Thông tin biến cục bộ phục vụ debug nếu được compiler phát sinh. |
| `RuntimeVisibleAnnotations` / `RuntimeInvisibleAnnotations` | Annotation được lưu trong class file theo chính sách retention. |

Ví dụ, phương thức:

~~~java
public <T extends Number> T first(List<T> values) throws IOException
~~~

có descriptor đã bị xóa generic:

~~~text
(Ljava/util/List;)Ljava/lang/Number;
~~~

Attribute `Signature` có thể lưu thông tin generic tương ứng; `Exceptions` lưu `java.io.IOException`. Không ghép các thông tin này thành một descriptor duy nhất.

## 9. Bytecode sử dụng constant pool như thế nào?

Nhiều lệnh bytecode tham chiếu trực tiếp đến constant pool:

| Bytecode | Mục đích thường gặp | Entry có thể tham chiếu |
|---|---|---|
| `ldc`, `ldc_w` | Đẩy hằng số loại 1 hoặc hằng chuỗi lên operand stack | Integer, Float, String, Class, MethodHandle, MethodType, Dynamic loại 1... tùy phiên bản |
| `ldc2_w` | Đẩy hằng số loại 2 lên operand stack | Long, Double hoặc Dynamic có kiểu loại 2 |
| `getfield`, `putfield` | Đọc/ghi field của đối tượng | Fieldref |
| `getstatic`, `putstatic` | Đọc/ghi field static | Fieldref |
| `invokevirtual` | Gọi phương thức instance theo dispatch ảo | Methodref |
| `invokestatic` | Gọi phương thức static | Methodref hoặc InterfaceMethodref theo quy tắc class file |
| `invokespecial` | Gọi constructor, private method hoặc lời gọi đặc biệt | Methodref hoặc InterfaceMethodref theo quy tắc class file |
| `invokeinterface` | Gọi phương thức qua interface | InterfaceMethodref |
| `invokedynamic` | Gọi call site động | InvokeDynamic |
| `new`, `anewarray`, `checkcast`, `instanceof` | Tạo đối tượng, tạo mảng tham chiếu hoặc kiểm tra kiểu | Class |

Lệnh chứa index, không chứa toàn bộ tên và descriptor. Khi thực thi, JVM có thể phân giải symbolic reference và lưu kết quả để sử dụng về sau. Chi tiết cache và cách tối ưu là phụ thuộc triển khai.

## 10. Ví dụ hoàn chỉnh: lần theo một lời gọi phương thức

Xét mã Java:

~~~java
package com.example;

public class Order {
    private long total;

    public Order(long total) {
        this.total = total;
    }

    public long addTax(int percent) {
        return total + total * percent / 100;
    }

    public static void main(String[] args) {
        Order order = new Order(120_000L);
        System.out.println(order.addTax(10));
    }
}
~~~

Biên dịch:

~~~bash
javac -g -d out src/com/example/Order.java
~~~

Xem constant pool, fields, methods và bytecode:

~~~bash
javap -classpath out -v -p com.example.Order
~~~

Trong output, có thể tìm các phần:

- `this_class`: entry `CONSTANT_Class` cho `com/example/Order`.
- `super_class`: entry cho `java/lang/Object`.
- Constant pool: các Utf8, Class, NameAndType, Fieldref, Methodref, String và số nguyên liên quan.
- `private long total`: field name `total`, descriptor `J`.
- `<init>(J)V`: constructor nhận một long, không trả giá trị.
- `addTax(I)J`: method nhận int và trả long.
- `main([Ljava/lang/String;)V`: method nhận mảng String và trả void.

Khi đọc bytecode của `addTax`, có thể gặp lệnh `getfield` tham chiếu đến Fieldref của `total:J`. Bytecode của constructor có thể dùng `putfield` để ghi giá trị `total`. Bytecode của `main` có thể dùng `new`, `invokespecial` để gọi constructor, rồi `invokevirtual` để gọi `addTax`.

Chỉ số constant pool cụ thể trong output có thể khác theo compiler và phiên bản JDK. Hãy lần theo index mà `javap` hiển thị trong chính tệp đã biên dịch.

## 11. Đọc output javap -v

Một phần output thường có hình dạng:

~~~text
Constant pool:
   #1 = Methodref          #2.#3
   #2 = Class              #4
   #3 = NameAndType        #5:#6
   #4 = Utf8               java/lang/Object
   #5 = Utf8               <init>
   #6 = Utf8               ()V
~~~

Có thể lần theo như sau:

1. `#1` là Methodref, chứa `class_index = #2` và `name_and_type_index = #3`.
2. `#2` là Class, trỏ đến `#4`, tên `java/lang/Object`.
3. `#3` là NameAndType, trỏ đến `#5` và `#6`.
4. `#5` là tên `<init>`; `#6` là descriptor `()V`.
5. Do đó, `#1` tham chiếu constructor không tham số của `java.lang.Object`.

Các cột trong output `javap` là cách hiển thị thuận tiện cho con người; class file thực lưu cấu trúc nhị phân và chỉ số tương ứng.

### Một số lệnh javap hữu ích

~~~bash
# In chi tiết constant pool, attributes và bytecode
javap -v -p -classpath out com.example.Order

# Chỉ xem bytecode đã giải mã
javap -c -p -classpath out com.example.Order

# Xem chữ ký public của một lớp
javap -s -classpath out com.example.Order

# Xem method descriptor
javap -s -p -classpath out com.example.Order
~~~

`-v` (verbose) là lựa chọn hữu ích nhất khi cần xem constant pool và attributes. `-s` hiển thị internal type signatures/descriptors. `-c` giải mã bytecode. `-p` bao gồm cả thành viên private.

## 12. Constant pool và quá trình linking

Constant pool trong class file lưu symbolic reference. Khi JVM nạp và liên kết lớp, các tham chiếu này được kiểm tra và phân giải theo quy tắc của JVM. Có thể hiểu ba bước liên kết:

- **Verification:** kiểm tra cấu trúc và tính hợp lệ của bytecode.
- **Preparation:** tạo cấu trúc cho biến static và gán giá trị mặc định.
- **Resolution:** chuyển symbolic reference thành tham chiếu có thể sử dụng trong runtime.

JVM có thể trì hoãn một số resolution đến khi tham chiếu được sử dụng. Vì vậy, lỗi liên kết có thể chỉ xuất hiện khi chương trình đi vào một nhánh gọi method hoặc truy cập field cụ thể.

### Lỗi thường liên quan đến name và descriptor

| Lỗi | Ý nghĩa khái quát | Nguyên nhân có thể |
|---|---|---|
| `NoSuchFieldError` | Không tìm thấy field được bytecode tham chiếu | Runtime nạp phiên bản lớp không còn field hoặc descriptor không khớp. |
| `NoSuchMethodError` | Không tìm thấy method được bytecode tham chiếu | Thư viện runtime khác phiên bản, method đổi tên hoặc descriptor đổi. |
| `IncompatibleClassChangeError` | Cách dùng thành viên không tương thích với định nghĩa được nạp | Field/method đổi static-instance, class/interface thay đổi hoặc cấu trúc không tương thích. |
| `IllegalAccessError` | Thành viên tồn tại nhưng không truy cập được theo quyền runtime | Quyền truy cập hoặc cấu trúc lớp thay đổi giữa compile và runtime. |
| `VerifyError` | Bytecode không vượt qua kiểm tra xác minh | Bytecode sai hoặc không tương thích với định nghĩa lớp phụ thuộc. |

Khi gặp lỗi liên kết, hãy kiểm tra đồng thời:

1. Lớp nào được compile và lớp nào thực sự được nạp lúc runtime.
2. Tên lớp nội bộ, tên thành viên và descriptor trong constant pool.
3. Class path/module path và các phiên bản JAR.
4. Class loader nào đã nạp từng lớp.
5. Thay đổi API giữa phiên bản compile-time và runtime.

Đừng chỉ kiểm tra tên method. Hai method cùng tên nhưng khác descriptor là hai tham chiếu khác nhau trong bytecode.

## 13. Những nhầm lẫn thường gặp

- **Constant pool không chỉ chứa số và chuỗi.** Nó còn chứa tên lớp, tên thành viên, descriptor, method handle và tham chiếu động.
- **Internal name không giống tên có dấu chấm trong source.** Package được phân tách bằng dấu `/`; lớp lồng nhau thường dùng `$`.
- **Descriptor không chứa tên method.** Nó chỉ mô tả tham số và kiểu trả về; NameAndType ghép tên với descriptor.
- **Descriptor không chứa generic argument.** Generic information có thể nằm trong attribute `Signature`.
- **Tên tham số không thuộc method descriptor.** Tên có thể được lưu trong attribute debug riêng.
- **Constant pool index không ổn định giữa các bản build.** Không dùng một index từ output cũ để diễn giải class file mới.
- **Symbolic reference không phải địa chỉ máy.** JVM phải phân giải theo quy tắc linking và class loading.
- **Heap object String không được lưu nguyên dạng trong CONSTANT_String.** Class file lưu entry tham chiếu đến Utf8; runtime tạo hoặc truy cập giá trị theo quy tắc JVM.

## Ghi nhớ

Constant pool là bảng hằng và tham chiếu ký hiệu của class file. `CONSTANT_Class` mô tả lớp bằng internal name; `CONSTANT_Fieldref`, `CONSTANT_Methodref` và `CONSTANT_InterfaceMethodref` liên kết lớp với thành viên; `CONSTANT_NameAndType` ghép tên và descriptor. Field descriptor mô tả một kiểu, còn method descriptor mô tả danh sách tham số cùng kiểu trả về.

Khi cần hiểu một lệnh bytecode đang truy cập thành viên nào, hãy lấy index mà lệnh sử dụng, lần theo constant pool entry, đọc internal class name, tên thành viên và descriptor. Cách đọc này biến output `javap -v` từ một danh sách index khó hiểu thành bản đồ liên kết giữa bytecode và cấu trúc lớp.
