# Type erasure, bridge method và dấu vết của ngôn ngữ trong class file

Generics trong Java cho phép trình biên dịch kiểm tra kiểu dữ liệu tại thời điểm biên dịch, nhưng JVM vẫn thực thi bytecode dựa trên các kiểu đã được xóa (type erasure). Vì vậy, một khai báo như **List<String>** thường được biểu diễn ở mức descriptor bằng **List**, còn thông tin kiểu tổng quát có thể được giữ trong thuộc tính metadata của class file. Khi một phương thức ghi đè có kiểu tham số tổng quát hoặc kiểu trả về hiệp biến, trình biên dịch có thể sinh thêm bridge method để duy trì quy tắc dispatch của JVM.

Những chi tiết này giải thích vì sao mã nguồn Java, chữ ký phương thức trong class file và các phương thức mà reflection nhìn thấy đôi khi khác nhau. Chúng cũng giúp đọc bytecode, điều tra lỗi tương thích nhị phân, hiểu stack trace và nhận diện dấu vết mà compiler hoặc ngôn ngữ nguồn để lại trong class file.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích type erasure và các quy tắc xóa kiểu của generic Java.
- Phân biệt method descriptor mà JVM dùng với thuộc tính Signature lưu thông tin generic.
- Giải thích vì sao compiler sinh bridge method và các cờ ACC_BRIDGE, ACC_SYNTHETIC.
- Dùng javap để quan sát descriptor, bytecode, bridge method và metadata.
- Nhận diện một số dấu vết của Java, Kotlin và các tính năng ngôn ngữ trong class file.

## 1. Vì sao Java dùng type erasure?

Generics được đưa vào Java để tăng an toàn kiểu và khả năng tái sử dụng mã. Ví dụ, một collection có thể khai báo rõ rằng nó chứa String:

~~~java
List<String> names = new ArrayList<>();
names.add("An");
String first = names.get(0);
~~~

Trình biên dịch kiểm tra lời gọi add và phép gán kết quả get theo kiểu String. Tuy nhiên, ở mức runtime truyền thống của Java, đối tượng ArrayList không tạo ra một lớp ArrayList<String> riêng biệt. Các tham số kiểu generic bị xóa theo quy tắc của ngôn ngữ trước khi bytecode được tạo.

Thiết kế này giúp duy trì khả năng tương thích với thư viện và bytecode Java được biên dịch trước khi generics xuất hiện. Một thư viện dùng collection không generic vẫn có thể tương tác với mã nguồn generic thông qua raw type, dù việc dùng raw type có thể gây cảnh báo và lỗi kiểu ở runtime.

### 1.1. Xóa kiểu không có nghĩa xóa mọi dấu vết generic

Cần tách hai khái niệm:

- **Kiểu dùng để thực thi:** JVM liên kết và gọi phương thức dựa trên descriptor đã xóa kiểu.
- **Metadata generic:** class file có thể giữ thuộc tính Signature để compiler khác và reflection khôi phục thông tin như List<String> hoặc T extends Number.

Do đó, generic type không còn là một kiểu runtime riêng để JVM kiểm tra từng phần tử, nhưng một phần khai báo generic vẫn có thể được đọc từ class file.

Ví dụ, đối tượng ArrayList<String> và ArrayList<Integer> đều có runtime class là java.util.ArrayList:

~~~java
List<String> strings = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();

System.out.println(strings.getClass() == numbers.getClass()); // true
~~~

JVM không phân biệt hai tham số kiểu này khi xác định lớp của object. Việc kiểm tra kiểu phần tử chủ yếu do compiler thực hiện ở những vị trí mà mã nguồn generic yêu cầu.

## 2. Các quy tắc xóa kiểu cơ bản

### 2.1. Type parameter không có bound bị xóa thành Object

Với khai báo:

~~~java
class Box<T> {
    private T value;

    public void set(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
~~~

Type parameter T không có bound tường minh nên được xóa thành Object. Ở mức bytecode, các trường và tham số liên quan đến T dùng kiểu Object.

Có thể hình dung phần khai báo sau khi xóa:

~~~java
class Box {
    private Object value;

    public void set(Object value) {
        this.value = value;
    }

    public Object get() {
        return value;
    }
}
~~~

Đây là mô hình giải thích, không phải mã nguồn mà compiler ghi ngược lại. Class file còn có thể giữ thuộc tính Signature để ghi rằng lớp nguồn thực tế là Box<T>.

### 2.2. Type parameter có bound bị xóa thành bound đầu tiên

Khi khai báo bound:

~~~java
class NumericBox<T extends Number> {
    private T value;
    public T get() {
        return value;
    }
}
~~~

T được xóa thành Number, không phải Object. Descriptor của phương thức get vì thế có kiểu trả về Number.

Với nhiều bound:

~~~java
class Measurement<T extends Number & Comparable<T>> {
    T value;
}
~~~

T được xóa thành bound đầu tiên, ở đây là Number. Thứ tự bound vì thế có ý nghĩa đối với binary representation. Theo quy tắc Java, nếu có một class bound thì nó phải đứng trước các interface bound.

### 2.3. Generic method cũng bị xóa kiểu

Một phương thức có type parameter riêng:

~~~java
public <T> T identity(T value) {
    return value;
}
~~~

T không có bound tường minh nên descriptor sau xóa tương đương:

~~~text
(Ljava/lang/Object;)Ljava/lang/Object;
~~~

Nếu phương thức khai báo T extends CharSequence, descriptor dùng CharSequence thay cho T.

### 2.4. Kiểu tham số hóa bị xóa về kiểu gốc

Các kiểu như List<String>, List<Integer> và List<?> đều dùng kiểu gốc List trong descriptor. Một kiểu lồng như Map<String, List<Integer>> cũng được xóa về Map ở mức descriptor.

Điều này dẫn đến một số giới hạn quen thuộc:

- Không thể kiểm tra value instanceof List<String> vì JVM không có thông tin runtime để phân biệt phần tử generic theo cách đó.
- Không thể tạo trực tiếp mảng của type parameter bằng new T[10], vì kiểu phần tử runtime của T không được giữ theo cách cần thiết cho thao tác này.
- Không thể khai báo hai overload chỉ khác tham số generic như process(List<String>) và process(List<Integer>), vì cả hai cùng xóa về descriptor nhận một List. Chúng gây name clash.

Ví dụ overload không hợp lệ:

~~~java
void process(List<String> values) { }
void process(List<Integer> values) { }
~~~

Sau erasure, cả hai đều có descriptor:

~~~text
(Ljava/util/List;)V
~~~

Class file không thể chứa hai phương thức cùng tên và cùng descriptor trong một lớp.

## 3. Descriptor và Signature trong class file

Để hiểu type erasure khi đọc bytecode, cần phân biệt **descriptor** với **Signature attribute**.

### 3.1. Method descriptor là hợp đồng mà JVM dùng để liên kết

Descriptor mô tả kiểu tham số và kiểu trả về của một phương thức theo định dạng JVM. Descriptor không chứa tham số kiểu generic như T hoặc String trong List<String>.

Một số ký hiệu kiểu cơ bản:

| Ký hiệu | Kiểu JVM |
|---|---|
| B | byte |
| C | char |
| D | double |
| F | float |
| I | int |
| J | long |
| S | short |
| Z | boolean |
| V | void (chỉ dùng làm kiểu trả về) |
| Ljava/lang/String; | tham chiếu đến lớp String |
| [I | mảng int |
| [Ljava/lang/String; | mảng String |

Descriptor phương thức có dạng:

~~~text
(parameter-descriptors)return-descriptor
~~~

Ví dụ:

| Khai báo Java | Descriptor |
|---|---|
| int count() | ()I |
| String find(int id) | (I)Ljava/lang/String; |
| void update(String name, long id) | (Ljava/lang/String;J)V |
| Object convert(Object value) | (Ljava/lang/Object;)Ljava/lang/Object; |

JVM dùng tên phương thức cùng descriptor để phân biệt các phương thức trong class file. Generic type không tạo ra một descriptor riêng cho từng tham số hóa.

### 3.2. Signature attribute giữ thông tin generic

Class file có thể chứa thuộc tính **Signature** để ghi thông tin generic ở cấp lớp, trường hoặc phương thức. Thuộc tính này là metadata phục vụ công cụ, compiler và reflection; nó không thay thế descriptor khi JVM liên kết lời gọi.

Ví dụ, với khai báo:

~~~java
public interface Repository<T> {
    T findById(long id);
    void save(T value);
}
~~~

Descriptor đã xóa kiểu của hai phương thức tương đương:

~~~text
findById: (J)Ljava/lang/Object;
save:     (Ljava/lang/Object;)V
~~~

Signature metadata có thể giữ các dạng generic tương đương:

~~~text
findById: (J)TT;
save:     (TT;)V
~~~

Với lớp triển khai Repository<String>, class signature có thể ghi rằng lớp triển khai Repository với tham số String. Cách viết chính xác trong output javap phụ thuộc tên package và constant pool, nhưng bản chất là thuộc tính Signature biểu diễn tham số hóa.

### 3.3. Signature không làm generic trở thành kiểu runtime

Sự tồn tại của Signature không có nghĩa JVM kiểm tra mọi giá trị được thêm vào List<String>. Nếu mã khác dùng raw type để thêm một Integer, thao tác có thể thành công; lỗi chỉ xuất hiện khi mã đã biên dịch giả định phần tử là String và thực hiện cast.

~~~java
List<String> names = new ArrayList<>();
List raw = names;
raw.add(42); // cảnh báo unchecked

String name = names.get(0); // ClassCastException tại runtime
~~~

Compiler chèn phép cast cần thiết ở vị trí sử dụng kết quả get. Do phần tử thật là Integer, phép cast sang String thất bại.

## 4. Compiler chèn cast ở đâu?

Type erasure làm cho một phương thức generic thường trả về kiểu đã xóa. Để giữ hành vi kiểu mà mã nguồn yêu cầu, compiler chèn cast vào bytecode tại vị trí cần dùng kiểu cụ thể.

~~~java
List<String> names = new ArrayList<>();
names.add("Lan");
String first = names.get(0);
~~~

Ở mức bytecode, lời gọi get của List trả về Object theo descriptor:

~~~text
invokeinterface java/util/List.get:(I)Ljava/lang/Object;
checkcast java/lang/String
~~~

Sau lời gọi get, lệnh checkcast kiểm tra object trả về có thể chuyển thành String hay không. Nếu không, JVM ném ClassCastException.

Điểm quan trọng:

- Generic type giúp compiler bắt lỗi sớm trong mã nguồn được kiểm tra kiểu.
- Descriptor đã xóa quyết định chữ ký thực thi.
- Cast được chèn ở nơi compiler cần khôi phục kiểu cụ thể.
- Raw type hoặc mã không an toàn có thể đưa giá trị sai kiểu vào cấu trúc dữ liệu và khiến cast thất bại ở runtime.

## 5. Bridge method giải quyết vấn đề gì?

Bridge method là phương thức do compiler sinh để bảo toàn quan hệ overriding và polymorphism sau khi generic type bị xóa. Bridge thường có các cờ ACC_BRIDGE và ACC_SYNTHETIC trong class file.

Xét interface:

~~~java
public interface Converter<T> {
    T convert(T value);
}
~~~

Lớp triển khai:

~~~java
public final class StringConverter implements Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}
~~~

Ở cấp mã nguồn, StringConverter triển khai convert(String) trả về String. Nhưng sau type erasure, phương thức trong Converter có chữ ký tương đương:

~~~java
Object convert(Object value);
~~~

Nếu chỉ có phương thức convert(String), nó không có descriptor giống phương thức đã xóa trong interface. JVM dispatch theo tên và descriptor, vì vậy compiler sinh thêm một bridge method trong StringConverter để nối hai chữ ký.

Mô hình bytecode của bridge:

~~~java
// Phương thức do compiler sinh, minh họa tương đương
public Object convert(Object value) {
    return convert((String) value);
}
~~~

Bridge nhận Object, cast sang String, gọi phương thức triển khai có kiểu cụ thể rồi trả kết quả dưới dạng Object.

### 5.1. Luồng dispatch qua bridge method

~~~java
Converter<String> converter = new StringConverter();
String result = converter.convert("  JVM  ");
~~~

Ở cấp bytecode, lời gọi qua biến Converter dùng descriptor đã xóa:

~~~text
invokeinterface Converter.convert:
    (Ljava/lang/Object;)Ljava/lang/Object;
~~~

Runtime tìm phương thức tương ứng trên đối tượng StringConverter. Bridge method có đúng descriptor này nên được chọn, sau đó chuyển tiếp đến convert(String). Tại phía caller, compiler có thể chèn checkcast String cho kết quả trả về.

Luồng có thể tóm tắt:

~~~text
Caller
  │ invokeinterface convert(Object):Object
  ▼
StringConverter.convert(Object)   [bridge, synthetic]
  │ checkcast String
  │ invokevirtual convert(String):String
  ▼
StringConverter.convert(String)  [phương thức viết trong mã nguồn]
  │
  ▼
Caller nhận Object rồi cast về String nếu cần
~~~

Bridge method giúp lời gọi qua interface generic tiếp tục hoạt động theo quy tắc dispatch của JVM dù kiểu tham số generic đã bị xóa.

### 5.2. Bridge method có thể xuất hiện với kiểu trả về hiệp biến

Bridge method không chỉ liên quan đến generic tham số. Java cho phép phương thức ghi đè có kiểu trả về hiệp biến (covariant return type), tức kiểu trả về của phương thức lớp con là kiểu con của kiểu trả về ở lớp cha.

~~~java
class Parent {
    Number value() {
        return 1;
    }
}

class Child extends Parent {
    @Override
    Integer value() {
        return 2;
    }
}
~~~

Ở cấp JVM, kiểu trả về nằm trong descriptor. Descriptor của Parent.value là ()Ljava/lang/Number;, còn Child.value là ()Ljava/lang/Integer;. Để duy trì overriding với descriptor mà mã đã biên dịch kỳ vọng, compiler có thể sinh bridge Number value() trong Child, chuyển tiếp đến Integer value().

Vì vậy, khi thấy một phương thức bridge, đừng kết luận rằng nó nhất thiết xuất phát từ generic. Covariant return cũng có thể cần bridge để duy trì tương thích ở mức descriptor.

## 6. Nhận diện bridge và synthetic method

Trong class file, hai cờ quan trọng là:

- **ACC_BRIDGE:** đánh dấu phương thức cầu nối do compiler sinh để duy trì quy tắc overriding sau khi xóa kiểu hoặc khi kiểu trả về hiệp biến.
- **ACC_SYNTHETIC:** đánh dấu thành phần được compiler hoặc công cụ sinh ra, không xuất hiện như một khai báo thông thường trong mã nguồn.

Một bridge method thường mang cả hai cờ. Tuy nhiên, synthetic method không nhất thiết là bridge. Compiler có thể sinh synthetic field hoặc method cho nhiều cơ chế khác, chẳng hạn truy cập thành viên lồng nhau ở một số target cũ hoặc hỗ trợ cấu trúc ngôn ngữ.

Reflection cung cấp cách kiểm tra:

~~~java
for (var method : StringConverter.class.getDeclaredMethods()) {
    System.out.println(method);
    System.out.println("bridge = " + method.isBridge());
    System.out.println("synthetic = " + method.isSynthetic());
}
~~~

Kết quả có thể chứa cả convert(String) và convert(Object). Phương thức thứ hai là bridge được compiler sinh ra. Thứ tự liệt kê các phương thức không nên được xem là cố định.

Khi viết framework dựa trên reflection, proxy, dependency injection hoặc bộ phân tích API, cần cân nhắc lọc bridge/synthetic nếu mục tiêu là liệt kê các phương thức mà lập trình viên khai báo. Ngược lại, khi phân tích dispatch hoặc bytecode, không được bỏ qua chúng vì chúng có thể là mắt xích cần thiết.

## 7. Quan sát type erasure và bridge bằng javap

JDK cung cấp công cụ javap để phân tích class file mà không cần đọc bytecode dạng hex.

### 7.1. Biên dịch ví dụ

Tổ chức hai file:

~~~java
// Converter.java
public interface Converter<T> {
    T convert(T value);
}
~~~

~~~java
// StringConverter.java
public final class StringConverter implements Converter<String> {
    @Override
    public String convert(String value) {
        return value.trim();
    }
}
~~~

Biên dịch:

~~~bash
javac -g -parameters -d out Converter.java StringConverter.java
~~~

Tùy chọn -g yêu cầu compiler ghi thông tin debug như dòng nguồn và biến cục bộ trong phạm vi hỗ trợ. Tùy chọn -parameters yêu cầu ghi tên tham số vào thuộc tính MethodParameters. Hai tùy chọn này ảnh hưởng metadata có sẵn để công cụ và reflection đọc, không thay đổi quy tắc erasure.

### 7.2. Xem descriptor và bytecode

~~~bash
javap -classpath out -p -s -c -v StringConverter
~~~

Các cờ javap có ý nghĩa:

| Cờ | Ý nghĩa |
|---|---|
| -p | Hiển thị cả thành viên private |
| -s | In descriptor của trường và phương thức |
| -c | Disassemble phần Code thành bytecode |
| -v | Hiển thị chi tiết class file, gồm flags và attributes |

Output rút gọn có thể thể hiện hai phương thức:

~~~text
public java.lang.String convert(java.lang.String);
  descriptor: (Ljava/lang/String;)Ljava/lang/String;
  flags: ACC_PUBLIC

public java.lang.Object convert(java.lang.Object);
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;
  flags: ACC_PUBLIC, ACC_BRIDGE, ACC_SYNTHETIC
  Code:
    aload_0
    aload_1
    checkcast     java/lang/String
    invokevirtual convert:(Ljava/lang/String;)Ljava/lang/String;
    areturn
~~~

Đây là output minh họa đã lược bớt constant-pool index, offset và các dòng phụ. Kết quả cụ thể có thể khác về cách trình bày giữa các phiên bản JDK, nhưng descriptor và vai trò của bridge là điểm cần quan sát.

### 7.3. Tìm Signature attribute

Chạy javap với -v trên interface Converter:

~~~bash
javap -classpath out -p -s -v Converter
~~~

Có thể thấy:

- Descriptor của convert là (Ljava/lang/Object;)Ljava/lang/Object;.
- Thuộc tính Signature của interface hoặc method ghi lại thông tin generic tương đương T và T convert(T).
- Lớp StringConverter có thể có Signature thể hiện nó triển khai Converter<String>.

Đọc đồng thời descriptor và Signature giúp phân biệt hợp đồng thực thi với metadata generic được giữ lại.

## 8. Dấu vết của ngôn ngữ và compiler trong class file

Class file lưu bytecode cùng một tập thuộc tính (attributes). Một số thuộc tính là thành phần của định dạng JVM; một số là metadata tùy chọn phục vụ debug, reflection hoặc tính năng ngôn ngữ. Khi phân tích một class file, các dấu vết này có thể giúp suy luận cách compiler tạo ra file và một phần cấu trúc mã nguồn.

### 8.1. Các thuộc tính thường gặp

| Attribute hoặc cờ | Dấu vết có thể cung cấp |
|---|---|
| Signature | Kiểu generic của lớp, trường hoặc phương thức |
| SourceFile | Tên file nguồn được compiler ghi nhận |
| LineNumberTable | Ánh xạ bytecode offset về số dòng nguồn |
| LocalVariableTable | Tên và kiểu biến cục bộ khi có debug information |
| LocalVariableTypeTable | Thông tin kiểu generic của biến cục bộ khi compiler ghi |
| MethodParameters | Tên và cờ của tham số phương thức khi được ghi |
| RuntimeVisibleAnnotations | Annotation cần có thể đọc lúc runtime |
| RuntimeInvisibleAnnotations | Annotation không được giữ ở runtime theo retention policy |
| InnerClasses, EnclosingMethod | Quan hệ giữa lớp lồng nhau và ngữ cảnh khai báo |
| NestHost, NestMembers | Quan hệ nestmate được hỗ trợ trong class file hiện đại |
| Record | Metadata về record component của record class |
| PermittedSubclasses | Danh sách lớp được phép kế thừa một sealed class/interface |

Không phải thuộc tính nào cũng luôn xuất hiện. Ví dụ, SourceFile và bảng dòng nguồn phụ thuộc compiler option; LocalVariableTable và LocalVariableTypeTable thường phụ thuộc việc ghi debug information; MethodParameters phụ thuộc tùy chọn biên dịch và compiler.

### 8.2. SourceFile và LineNumberTable

SourceFile thường giữ tên file nguồn, còn LineNumberTable ánh xạ một số bytecode offset về số dòng. Khi JVM tạo stack trace, thông tin dòng giúp hiển thị tên file và số dòng nếu dữ liệu phù hợp còn tồn tại.

Nếu class file được biên dịch không có debug line information, hoặc bị xử lý bởi công cụ làm mất thuộc tính này, stack trace có thể hiển thị Unknown Source hoặc không có số dòng chính xác.

LineNumberTable không chứa nguyên văn mã nguồn. Nó chỉ là ánh xạ vị trí bytecode sang số dòng để phục vụ chẩn đoán.

### 8.3. LocalVariableTable và LocalVariableTypeTable

LocalVariableTable có thể lưu tên biến, descriptor, slot và phạm vi bytecode mà biến có hiệu lực. LocalVariableTypeTable có thể bổ sung chữ ký generic cho biến cục bộ, ví dụ List<String>.

Thông tin này hữu ích khi đọc bytecode hoặc debug, nhưng không phải lúc nào cũng có. Java không yêu cầu mọi class file phải chứa tên biến cục bộ; compiler có thể loại bỏ dữ liệu debug để giảm kích thước file.

### 8.4. Annotation và metadata do ngôn ngữ tạo ra

Annotation có retention khác nhau:

- RetentionPolicy.RUNTIME thường được lưu trong RuntimeVisibleAnnotations để reflection đọc được.
- RetentionPolicy.CLASS có thể được lưu trong RuntimeInvisibleAnnotations, không nhất thiết được cung cấp qua reflection runtime thông thường.
- RetentionPolicy.SOURCE không được lưu trong class file.

Một số ngôn ngữ hoặc compiler lưu thêm metadata riêng. Ví dụ, compiler Kotlin thường ghi annotation kotlin.Metadata trong class file. Metadata này giúp công cụ Kotlin reflection và compiler khôi phục các khái niệm của Kotlin mà JVM descriptor thuần không biểu diễn đầy đủ. Đây là annotation do hệ sinh thái Kotlin định nghĩa, không phải một thuộc tính chuẩn riêng của định dạng class file.

Không thể kết luận chắc chắn ngôn ngữ nguồn chỉ từ một dấu vết đơn lẻ. Nhiều compiler có thể tạo ra bytecode tương tự; công cụ chuyển đổi hoặc obfuscator cũng có thể sửa, xóa hoặc bổ sung metadata.

### 8.5. Dấu vết của tính năng ngôn ngữ hiện đại

Một số tính năng Java mới có biểu diễn rõ trong class file:

- **Nestmates:** NestHost và NestMembers mô tả nhóm lớp được quyền truy cập thành viên private theo cơ chế nestmate.
- **Records:** Record attribute ghi danh sách record component; compiler cũng sinh các phương thức và thành viên phục vụ ngữ nghĩa record.
- **Sealed classes:** PermittedSubclasses ghi các lớp được phép mở rộng một sealed class hoặc triển khai một sealed interface.

Các thuộc tính này giúp công cụ hiểu cấu trúc class file ở mức cao hơn. Tuy nhiên, không phải mọi đặc điểm ngôn ngữ đều được biểu diễn bằng một attribute riêng; một số đặc điểm chỉ thể hiện qua bytecode và quy ước compiler.

## 9. Generic reflection: phần nào còn đọc được?

Reflection có thể đọc metadata generic nếu class file còn thuộc tính Signature:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

public class InspectGeneric {
    public static void main(String[] args) throws Exception {
        Method method = Repository.class.getMethod("findById", long.class);

        Type erasedReturn = method.getReturnType();
        Type genericReturn = method.getGenericReturnType();

        System.out.println(erasedReturn);
        System.out.println(genericReturn);
    }
}
~~~

Trong ví dụ Repository<T>, getReturnType() trả về lớp runtime đã xóa (ví dụ Object nếu T không có bound), trong khi getGenericReturnType() có thể trả về TypeVariable đại diện cho T.

Tương tự:

- getGenericSuperclass() có thể đọc kiểu superclass có tham số.
- getGenericInterfaces() có thể đọc interface generic mà lớp triển khai.
- getGenericParameterTypes() có thể đọc kiểu tham số generic của phương thức.
- isBridge() và isSynthetic() giúp nhận diện phương thức do compiler sinh.

Reflection đọc metadata của khai báo, không khôi phục được kiểu phần tử thực tế của một object collection bất kỳ. Với một object ArrayList tại runtime, không thể hỏi chắc chắn nó đang chứa String hay Integer chỉ dựa vào class của object.

## 10. Ứng dụng khi phân tích runtime và công cụ

Hiểu type erasure và bridge method hữu ích trong nhiều tình huống:

- **Đọc stack trace:** một frame có thể trỏ đến bridge method hoặc dòng bytecode do compiler sinh. Kết hợp javap với line table giúp xác định luồng gọi thực tế.
- **Phân tích reflection:** framework có thể nhìn thấy cả phương thức nguồn và bridge. Cần quyết định có lọc isBridge() hoặc isSynthetic() hay không tùy mục đích.
- **Tương thích nhị phân:** thay đổi generic signature đôi khi không thay đổi descriptor đã xóa, nhưng thay đổi kiểu bound đầu tiên hoặc chữ ký sau erasure có thể làm thay đổi binary contract.
- **Điều tra ClassCastException:** tìm lệnh checkcast được compiler chèn sau lời gọi generic để xác định vị trí giá trị sai kiểu đi vào.
- **Phân tích bytecode do nhiều ngôn ngữ tạo:** đọc annotation, attributes, flags và cấu trúc bytecode để nhận biết compiler metadata, đồng thời tránh suy luận quá mức về ngôn ngữ nguồn.

Khi một thư viện generic thay đổi API, hãy kiểm tra cả source compatibility lẫn binary compatibility. Một thay đổi có vẻ nhỏ trong mã nguồn có thể ảnh hưởng descriptor mà client đã biên dịch dùng để liên kết.

## 11. Quy trình đọc một class file có generic

Khi cần giải thích vì sao class file có phương thức khác mã nguồn, có thể làm theo quy trình:

1. Xác định JDK/compiler đã tạo class file nếu có thể; ghi nhận phiên bản và tùy chọn biên dịch.
2. Chạy javap với -p -s -c -v để xem thành viên, descriptor, bytecode, flags và attributes.
3. So sánh descriptor với Signature để xác định phần generic nào đã bị xóa và phần nào còn trong metadata.
4. Tìm ACC_BRIDGE và ACC_SYNTHETIC; đọc bytecode của bridge để xem cast và lời gọi chuyển tiếp.
5. Kiểm tra checkcast ở caller nếu cần tìm nơi lỗi ClassCastException xuất hiện.
6. Đối chiếu SourceFile, LineNumberTable, LocalVariableTable và annotation để hiểu mức metadata còn lại.
7. Dùng reflection để kiểm tra hành vi mà ứng dụng nhìn thấy, đồng thời phân biệt thông tin khai báo với trạng thái object thực tế.

Nếu class file đã qua obfuscation, shading, instrumentation hoặc bytecode enhancement, metadata có thể không còn nguyên dạng ban đầu. Hãy coi các dấu vết là bằng chứng kỹ thuật để kiểm tra, không phải bằng chứng tuyệt đối về mã nguồn ban đầu.

## 12. Những nhầm lẫn thường gặp

1. **“Type erasure xóa sạch mọi thông tin generic khỏi class file.”** Không đúng. Descriptor đã xóa được dùng cho thực thi, nhưng Signature attribute có thể giữ metadata generic.
2. **“JVM biết một ArrayList chứa String.”** Không đúng. Runtime class của ArrayList không phụ thuộc tham số kiểu; compiler kiểm tra kiểu và chèn cast tại những vị trí cần thiết.
3. **“Bridge method là phương thức mà lập trình viên phải tự viết.”** Thông thường compiler sinh bridge để giữ overriding sau erasure hoặc kiểu trả về hiệp biến.
4. **“Mọi synthetic method đều là bridge.”** Không đúng. Bridge là một loại phương thức synthetic, nhưng synthetic còn phục vụ nhiều cấu trúc compiler-generated khác.
5. **“Bridge method làm thay đổi API nguồn.”** Không nhất thiết. Bridge là cơ chế ở class file để duy trì hành vi dispatch của khai báo nguồn.
6. **“Signature attribute là descriptor JVM dùng để gọi phương thức.”** Không đúng. Descriptor là phần quyết định liên kết bytecode; Signature lưu metadata generic.
7. **“Có SourceFile nghĩa là class file chứa mã nguồn.”** Không đúng. SourceFile thường chỉ lưu tên file, còn LineNumberTable lưu ánh xạ bytecode với số dòng.
8. **“Nhìn thấy một annotation là xác định được chắc chắn ngôn ngữ nguồn.”** Không đủ. Metadata có thể bị xóa hoặc tạo thêm bởi compiler, plugin và công cụ xử lý bytecode.

## Kết luận

Type erasure chuyển tham số kiểu generic về kiểu gốc hoặc bound đầu tiên để tạo descriptor mà JVM có thể thực thi. Compiler chèn cast tại những vị trí cần khôi phục kiểu cụ thể và sinh bridge method khi cần bảo toàn overriding hoặc kiểu trả về hiệp biến. Class file có thể giữ Signature cùng nhiều attributes khác để phục vụ reflection, debug và các tính năng ngôn ngữ.

Khi phân tích bytecode, hãy đọc descriptor, Signature, flags và phần Code cùng nhau. javap cho thấy hợp đồng mà JVM thực thi và metadata mà compiler để lại; reflection giúp kiểm tra cách các khai báo đó được nhìn thấy ở runtime. Kết hợp các nguồn này giúp giải thích chính xác hơn hành vi của generic, bridge method và các dấu vết ngôn ngữ trong JVM.
