# Compact Strings và ảnh hưởng tới biểu diễn nội dung chuỗi

Chuỗi Java có API quen thuộc như length(), charAt(), substring() và getBytes(). Tuy nhiên, cách JVM lưu nội dung chuỗi trong bộ nhớ đã thay đổi đáng kể từ JDK 9. Với Compact Strings, HotSpot có thể lưu một String bằng một byte cho mỗi ký tự thuộc tập Latin-1, thay vì luôn dùng hai byte cho mỗi đơn vị mã UTF-16 như cách biểu diễn phổ biến trước đó.

Thay đổi này giảm dung lượng heap cho nhiều ứng dụng có nhiều chuỗi tiếng Anh, số, mã định danh, tên thuộc Latin-1 và dữ liệu giao thức. Đồng thời, nó đặt ra một số câu hỏi quan trọng: chuỗi Unicode được biểu diễn ra sao, vì sao một ký tự ngoài Latin-1 có thể làm cả chuỗi dùng UTF-16, và việc tiết kiệm bộ nhớ có ảnh hưởng thế nào tới CPU, GC và hiệu năng ứng dụng?

Bài học thuộc chương **Đối tượng và tham chiếu** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích mục tiêu và cơ chế tổng quát của Compact Strings được giới thiệu trong JDK 9.
- Phân biệt cách biểu diễn chuỗi bằng char[] và cách biểu diễn bằng byte[] kết hợp coder.
- Xác định khi nào nội dung chuỗi có thể dùng Latin-1 và khi nào cần UTF-16.
- Phân biệt UTF-8 dùng để mã hóa dữ liệu bên ngoài với cách String được lưu nội bộ.
- Giải thích quan hệ giữa UTF-16 code unit, Unicode code point và String.length().
- Đánh giá tác động của Compact Strings tới heap, GC, cache locality và chi phí xử lý.
- Đo lường ảnh hưởng bằng JOL, heap dump, JFR và benchmark có kiểm soát.

## 1. Vì sao JVM thay đổi cách lưu String?

String là kiểu dữ liệu xuất hiện ở hầu hết ứng dụng Java: tên người dùng, URL, JSON, log, SQL, header HTTP, thông điệp, mã định danh và dữ liệu cấu hình. Một ứng dụng server có thể tạo và giữ hàng triệu String trong heap.

Trong nhiều ứng dụng, phần lớn chuỗi chỉ chứa ký tự ASCII hoặc các ký tự nằm trong tập Latin-1. Nếu mọi ký tự luôn chiếm hai byte trong bộ nhớ, ứng dụng phải dành dung lượng lớn hơn mức cần thiết cho nhóm dữ liệu phổ biến này.

JEP 254, được triển khai trong JDK 9, giới thiệu **Compact Strings** để giảm footprint bộ nhớ của String. Thay đổi cốt lõi trong HotSpot là sử dụng một mảng byte[] cùng một trường mã hóa (coder) để xác định cách giải mã nội dung:

- Nếu mọi ký tự của chuỗi có thể biểu diễn bằng Latin-1, lưu mỗi đơn vị mã bằng một byte.
- Nếu có ký tự không thể biểu diễn bằng Latin-1, lưu chuỗi theo UTF-16, dùng hai byte cho mỗi đơn vị mã.

Cách biểu diễn này cho phép nhiều chuỗi chỉ dùng một nửa dung lượng payload so với lưu UTF-16 hai byte cho mỗi đơn vị mã.

### Trước và sau Compact Strings

Minh họa khái niệm với chuỗi Hello:

~~~text
Trước Compact Strings (mô hình char[] UTF-16)
String
  |
  +--> char[]
       [ H ][ e ][ l ][ l ][ o ]
        2B   2B  2B  2B  2B
       Payload: 10 byte

Compact Strings khi nội dung thuộc Latin-1
String
  |
  +--> byte[]  + coder = LATIN1
       [ H ][ e ][ l ][ l ][ o ]
        1B   1B  1B  1B  1B
       Payload: 5 byte
~~~

Đây là so sánh payload dữ liệu trong mảng. Tổng kích thước object trong heap còn bao gồm header, tham chiếu tới mảng, metadata căn chỉnh và các chi tiết triển khai khác. Vì vậy, không thể kết luận toàn bộ object String giảm chính xác 50%.

### Compact Strings không thay đổi API String

Chương trình vẫn thao tác qua cùng API công khai:

~~~java
String message = "Hello";
System.out.println(message.length());
System.out.println(message.charAt(0));
~~~

Mã nguồn không cần biết String đang dùng Latin-1 hay UTF-16. JVM và thư viện lớp xử lý coder nội bộ. Đây là chi tiết triển khai, không phải một bảo đảm rằng mọi JVM hoặc mọi phiên bản Java phải dùng chính xác byte[] và trường coder như HotSpot.

## 2. Latin-1 và UTF-16 trong Compact Strings

### Latin-1 là gì?

Latin-1, còn gọi là ISO-8859-1, có 256 giá trị ký tự với mã từ U+0000 tới U+00FF. Nhóm này gồm:

- Các ký tự ASCII cơ bản như chữ cái tiếng Anh, chữ số và dấu câu.
- Một số ký tự điều khiển.
- Các ký tự Latin có dấu như é, ñ, ö và à.
- Một số ký hiệu như £, © và °.

Ví dụ, các chuỗi sau có thể biểu diễn bằng Latin-1:

~~~java
String a = "Hello";
String b = "café";
String c = "Price: 25 £";
~~~

ASCII là tập con của Latin-1. Do đó, chuỗi chỉ chứa ASCII cũng đủ điều kiện dùng dạng Latin-1.

Latin-1 không chứa toàn bộ Unicode. Ví dụ:

~~~java
String euro = "€";       // U+20AC
String vietnamese = "Tiếng Việt";
String emoji = "🙂";     // U+1F642
~~~

Các ký tự như dấu Euro, nhiều ký tự tiếng Việt và emoji không thể biểu diễn trong Latin-1. Chuỗi có những ký tự này cần dùng biểu diễn UTF-16 trong mô hình Compact Strings của HotSpot.

### Quy tắc coder áp dụng cho toàn chuỗi

Compact Strings chọn cách biểu diễn cho từng String. Nếu tất cả nội dung nằm trong phạm vi Latin-1, chuỗi có thể dùng coder Latin-1. Chỉ cần có một đơn vị mã không thể biểu diễn bằng Latin-1, toàn bộ nội dung chuỗi phải dùng coder UTF-16.

Ví dụ:

~~~java
String first = "Server-01";
String second = "Server-01 €";
~~~

first có thể dùng Latin-1. second chứa ký tự Euro, nên cần UTF-16 cho toàn bộ nội dung. Các ký tự ASCII trong second cũng được lưu trong mảng theo dạng UTF-16, không tách riêng thành vùng Latin-1.

Điều này có nghĩa một ký tự ngoài Latin-1 có thể làm tăng gấp đôi payload của cả chuỗi so với trường hợp mọi ký tự đều dùng được Latin-1.

### Coder là chi tiết nội bộ

Trong HotSpot, triển khai String có trường coder để phân biệt cách giải mã mảng byte. Các tên và giá trị nội bộ như LATIN1 hoặc UTF16 là chi tiết implementation. Không truy cập chúng bằng reflection, Unsafe hoặc giả định về bố cục object trong mã ứng dụng thông thường.

Hãy dựa vào API công khai của String và công cụ đo bộ nhớ để quan sát kết quả. Không nên viết logic nghiệp vụ phụ thuộc vào coder nội bộ.

## 3. Compact Strings và Unicode: code unit khác code point

Một điểm dễ gây nhầm lẫn là Java String không định nghĩa length() theo số ký tự mà người dùng nhìn thấy. API String biểu diễn nội dung theo chuỗi UTF-16 code unit.

- **Code unit:** đơn vị 16-bit trong biểu diễn UTF-16.
- **Code point:** giá trị Unicode xác định một ký tự trong bảng mã Unicode.
- **Grapheme cluster:** đơn vị văn bản mà người dùng thường cảm nhận là một ký tự hiển thị; có thể gồm nhiều code point.

### Ký tự BMP

Các code point trong Basic Multilingual Plane (BMP), từ U+0000 tới U+FFFF, thường được biểu diễn bằng một UTF-16 code unit, ngoại trừ vùng surrogate được dành cho cơ chế cặp surrogate.

Ví dụ:

~~~java
String text = "Aé€";
System.out.println(text.length()); // 3
~~~

Chuỗi có ba code unit. Tuy nhiên, trong Compact Strings, A và é thuộc Latin-1 nhưng € không thuộc Latin-1, nên toàn bộ String cần coder UTF-16.

### Ký tự ngoài BMP và surrogate pair

Các code point ngoài BMP, chẳng hạn emoji, được biểu diễn bằng hai UTF-16 code unit: một high surrogate và một low surrogate.

~~~java
String face = "🙂";

System.out.println(face.length());                       // 2
System.out.println(face.codePointCount(0, face.length())); // 1
System.out.println(face.charAt(0));                      // high surrogate
System.out.println(face.charAt(1));                      // low surrogate
~~~

Vì vậy:

- length() trả về số UTF-16 code unit.
- charAt(index) trả về một giá trị char, tức một code unit.
- codePointCount() đếm số Unicode code point trong đoạn.
- codePoints() tạo IntStream các code point.

Compact Strings không thay đổi các quy tắc API này. Dù String được lưu nội bộ bằng Latin-1 hay UTF-16, chương trình vẫn quan sát cùng ngữ nghĩa String.

### Code point vẫn chưa phải ký tự hiển thị

Một ký tự tiếng Việt có thể được biểu diễn bằng một code point dựng sẵn hoặc một chuỗi gồm chữ cái và dấu kết hợp. Ví dụ, ký tự có dấu có thể có dạng:

- Một code point đã được dựng sẵn (precomposed).
- Một code point chữ cái cộng thêm một hoặc nhiều combining mark.

Hai chuỗi có thể hiển thị giống nhau nhưng khác số code point và code unit nếu không được chuẩn hóa Unicode. Compact Strings không tự chuẩn hóa nội dung và không làm cho hai dạng này trở thành cùng một chuỗi.

Nếu nghiệp vụ cần so sánh hoặc chuẩn hóa Unicode, hãy dùng java.text.Normalizer theo quy tắc nghiệp vụ. Không dùng kích thước lưu trữ để suy luận số ký tự mà người dùng nhìn thấy.

## 4. Ước lượng ảnh hưởng tới bộ nhớ

Giả sử chuỗi có N UTF-16 code unit và chỉ chứa các ký tự Latin-1:

| Cách biểu diễn | Payload mảng dữ liệu |
|---|---:|
| char[] hai byte mỗi code unit | Xấp xỉ 2 × N byte |
| Compact Strings Latin-1 | Xấp xỉ N byte |
| Compact Strings UTF-16 | Xấp xỉ 2 × N byte |

Với chuỗi Latin-1, payload dữ liệu có thể giảm khoảng một nửa. Với chuỗi cần UTF-16, payload vẫn cần khoảng hai byte cho mỗi code unit.

### Ví dụ ước lượng

Giả sử ứng dụng giữ 1.000.000 chuỗi, mỗi chuỗi có 40 code unit và đều thuộc Latin-1.

Theo mô hình char[]:

~~~text
1.000.000 × 40 × 2 byte
= 80.000.000 byte
≈ 76,3 MiB payload
~~~

Theo mô hình Compact Strings Latin-1:

~~~text
1.000.000 × 40 × 1 byte
= 40.000.000 byte
≈ 38,1 MiB payload
~~~

Mức tiết kiệm payload lý thuyết là khoảng 38,1 MiB. Phép tính chưa tính header của từng String, header của từng array, tham chiếu, căn chỉnh object và các cấu trúc khác. Tổng heap thực tế sẽ khác.

### Tại sao không thể lấy payload làm toàn bộ kích thước String?

Một String thường có:

- Object header.
- Tham chiếu tới mảng dữ liệu.
- Trường lưu hash hoặc trạng thái nội bộ tùy phiên bản.
- Mảng byte hoặc char với header riêng.
- Padding/alignment theo JVM.

Nếu chuỗi rất ngắn, phần header và object overhead có thể lớn hơn payload. Giảm một byte cho mỗi ký tự không có nghĩa tổng footprint của một String ngắn giảm một nửa.

### Tác động phụ thuộc phân bố dữ liệu

Lợi ích lớn nhất thường xuất hiện khi:

- Ứng dụng giữ nhiều chuỗi ASCII/Latin-1.
- Chuỗi có độ dài vừa hoặc lớn.
- Nhiều object String được giữ đồng thời trong heap.
- Dữ liệu text có tỷ lệ cao trong object graph.

Lợi ích nhỏ hơn nếu phần lớn chuỗi chứa ký tự ngoài Latin-1 hoặc rất ngắn. Với ứng dụng có dữ liệu đa ngôn ngữ phong phú, cần đo phân bố thực tế thay vì giả định mọi chuỗi đều tiết kiệm một nửa.

## 5. Compact Strings và chi phí CPU

Giảm dung lượng bộ nhớ là mục tiêu chính, nhưng thay đổi biểu diễn cũng ảnh hưởng tới cách thư viện xử lý chuỗi.

### Đọc ký tự từ Latin-1

Khi chương trình gọi charAt(), API phải trả về char, tức một UTF-16 code unit. Nếu nội dung đang lưu bằng Latin-1, implementation cần diễn giải byte thành giá trị char phù hợp.

### Xử lý chuỗi UTF-16

Với coder UTF-16, implementation đọc các đơn vị mã từ byte array theo quy tắc nội bộ. Các phép so sánh, tìm kiếm, copy và tạo chuỗi con có thể có đường xử lý chuyên biệt theo coder.

### So sánh và nối chuỗi

Các thao tác như equals, compareTo, indexOf, substring, concat và replace có thể dùng implementation tối ưu theo coder. Khi kết quả cần biểu diễn được bằng Latin-1, runtime có thể tạo kết quả dạng compact; nếu kết quả có ký tự ngoài Latin-1, kết quả cần UTF-16.

Không nên suy luận rằng Compact Strings luôn làm mọi thao tác nhanh hơn hoặc chậm hơn. Hiệu năng phụ thuộc:

- Tỷ lệ chuỗi Latin-1 và UTF-16.
- Độ dài và tần suất thao tác.
- Cách ứng dụng tạo, nối, so sánh và tìm kiếm chuỗi.
- JIT compiler và intrinsic được runtime sử dụng.
- CPU, JDK vendor và phiên bản cụ thể.
- Áp lực cấp phát và GC của toàn ứng dụng.

### Tác động tới cache locality và GC

Payload nhỏ hơn có thể giúp nhiều dữ liệu chuỗi nằm trong cùng vùng cache CPU hoặc cùng một lượng heap. Nó cũng có thể làm giảm số byte phải quét, sao chép hoặc thu hồi trong một số workload.

Nếu ứng dụng giữ nhiều chuỗi Latin-1, footprint heap nhỏ hơn có thể làm giảm áp lực GC và tăng khả năng giữ dữ liệu trong heap. Tuy nhiên, kết quả phụ thuộc collector, allocation rate, object lifetime và các phần khác của object graph.

Compact Strings không thay thế việc thiết kế vòng đời object, giới hạn cache hoặc tránh giữ tham chiếu không cần thiết.

## 6. Compact Strings không phải UTF-8

Đây là điểm cần phân biệt rõ:

- **UTF-8** thường dùng để mã hóa văn bản khi lưu file, truyền qua network hoặc ghi vào một định dạng dữ liệu.
- **Compact Strings** là cách HotSpot tối ưu biểu diễn nội bộ của String, chọn Latin-1 hoặc UTF-16 theo nội dung.

Ví dụ đọc file UTF-8:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(
        Path.of("message.txt"),
        StandardCharsets.UTF_8);
~~~

Ở đây, UTF-8 là charset dùng để giải mã byte từ file thành nội dung String. Sau khi giải mã, HotSpot có thể lưu String bằng Latin-1 nếu mọi ký tự thuộc phạm vi đó; nếu không, nó dùng UTF-16.

Khi ghi file:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
Files.write(Path.of("output.txt"), bytes);
~~~

getBytes(UTF_8) tạo byte sequence UTF-8 cho dữ liệu bên ngoài. Số byte trong mảng này không phải số byte mà String đang chiếm trong heap.

### Ví dụ về độ dài khác nhau

~~~java
String value = "café";

int codeUnits = value.length();
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
~~~

Với chuỗi này:

- String có 4 UTF-16 code unit.
- UTF-8 cần 5 byte cho dữ liệu đã mã hóa.
- Compact Strings có thể lưu payload nội bộ bằng 4 byte Latin-1.

Ba con số trả lời ba câu hỏi khác nhau. Không dùng getBytes(UTF_8).length để suy ra kích thước object String trong heap.

## 7. StringBuilder và StringBuffer

Nối chuỗi lặp đi lặp lại bằng toán tử + trong vòng lặp có thể tạo nhiều object trung gian. StringBuilder là lựa chọn phổ biến khi cần xây dựng chuỗi trong một luồng.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Order-");
builder.append(12345);
builder.append("-paid");

String result = builder.toString();
~~~

Trong các phiên bản HotSpot hiện đại, các lớp xây dựng chuỗi cũng có thể sử dụng biểu diễn compact tương tự để giảm bộ nhớ cho nội dung phù hợp. Đây vẫn là chi tiết implementation, không phải điều mà chương trình nên truy cập trực tiếp.

### Builder có thể phải mở rộng biểu diễn

Nếu builder ban đầu chỉ chứa nội dung Latin-1 rồi được append một ký tự ngoài Latin-1, backing storage có thể phải chuyển sang dạng UTF-16 để biểu diễn toàn bộ nội dung.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Order-123");
builder.append(" €");
String result = builder.toString();
~~~

Sau khi thêm ký tự Euro, nội dung không còn hoàn toàn thuộc Latin-1. Implementation cần một biểu diễn có thể giữ mọi code unit.

Việc chuyển đổi có thể tạo thêm công việc và cấp phát. Tuy nhiên, không nên tự tối ưu bằng cách chia chuỗi thành nhiều phần chỉ để giữ coder Latin-1 nếu điều đó làm phức tạp logic hoặc tăng số object. Hãy đo workload thực tế.

### Chọn StringBuilder hay StringBuffer

- StringBuilder không đồng bộ hóa từng thao tác và phù hợp khi builder chỉ được dùng trong một luồng.
- StringBuffer có các phương thức đồng bộ hóa để hỗ trợ truy cập đồng thời, nhưng vẫn cần xem xét thiết kế chia sẻ trạng thái.

Compact Strings không làm thay đổi quy tắc thread safety của hai lớp này.

## 8. Compact Strings khác String Pool và String Deduplication

Ba cơ chế này thường bị nhầm vì đều có thể giảm bộ nhớ liên quan đến chuỗi, nhưng chúng giải quyết vấn đề khác nhau.

### Compact Strings

Compact Strings giảm payload cần thiết để lưu một String khi nội dung có thể biểu diễn bằng Latin-1. Một object String vẫn là một object riêng.

### String.intern() và String Pool

String Pool giữ các chuỗi canonical để các nơi trong ứng dụng có thể nhận cùng một tham chiếu cho chuỗi được intern.

~~~java
String first = new String("service");
String second = new String("service");

String canonical = first.intern();
~~~

Interning liên quan đến việc chuẩn hóa identity/tham chiếu của chuỗi. Nó không phải thuật toán nén nội dung. Việc gọi intern cho mọi chuỗi tùy tiện không phải lúc nào cũng có lợi; cần cân nhắc số lượng chuỗi, lifetime và chi phí quản lý pool.

### String Deduplication

Một số garbage collector có cơ chế String Deduplication để các String có nội dung bằng nhau có thể chia sẻ mảng dữ liệu nền. Các object String vẫn có thể là những object khác nhau, nhưng backing storage có thể được dùng chung theo cơ chế của collector.

Ví dụ, hai object String độc lập có nội dung giống nhau có thể chia sẻ cùng dữ liệu nền sau khi deduplication. Cơ chế này khác Compact Strings:

| Cơ chế | Mục tiêu | Điều được chia sẻ hoặc tối ưu |
|---|---|---|
| Compact Strings | Dùng ít byte hơn cho mỗi nội dung Latin-1 | Cách mã hóa payload của một String |
| String.intern() | Canonical hóa chuỗi và tham chiếu | Tham chiếu tới String canonical |
| String Deduplication | Tránh giữ nhiều bản sao nội dung | Mảng dữ liệu nền giữa các String |

String Deduplication phụ thuộc collector và cấu hình JDK. Ví dụ, HotSpot G1 cung cấp tùy chọn liên quan tới String Deduplication. Không mặc định mọi collector hoặc mọi JVM đều hỗ trợ cùng cách cấu hình.

## 9. Kiểm tra Compact Strings trên HotSpot

Compact Strings được bật mặc định trong HotSpot từ JDK 9. Có thể kiểm tra flag của JVM đang dùng:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tìm flag:

~~~text
CompactStrings
~~~

Với HotSpot hỗ trợ flag này, có thể thử khởi chạy JVM với Compact Strings bị tắt:

~~~bash
java -XX:-CompactStrings -jar application.jar
~~~

Hoặc bật rõ ràng:

~~~bash
java -XX:+CompactStrings -jar application.jar
~~~

Đây là tùy chọn HotSpot, không phải cờ portable được bảo đảm cho mọi JVM implementation. Kiểm tra output và tài liệu của đúng JDK đang chạy trước khi dùng.

### Khi nào nên thử tắt?

Tắt Compact Strings có thể hữu ích trong một thử nghiệm benchmark có kiểm soát để so sánh footprint hoặc thời gian xử lý. Nó không phải khuyến nghị mặc định cho production. Việc tắt có thể làm tăng đáng kể bộ nhớ cho workload có nhiều chuỗi Latin-1.

Nếu một workload cụ thể chậm hơn khi Compact Strings bật, hãy tìm nguyên nhân bằng benchmark và profiling trước khi thay đổi flag. Không kết luận chỉ từ một phép đo ngắn hoặc một lần chạy.

## 10. Đo lường footprint và hiệu năng

Để đánh giá Compact Strings, cần đo đúng đại lượng. Kích thước payload, retained heap, allocation rate và thời gian CPU là các chỉ số khác nhau.

### 10.1. Tạo tập dữ liệu có phân bố rõ ràng

Ví dụ tạo chuỗi Latin-1 và chuỗi cần UTF-16:

~~~java
import java.util.ArrayList;
import java.util.List;

public class StringDataset {
    public static List<String> latin1(int count) {
        List<String> values = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            values.add("user-" + i + "-cafe");
        }

        return values;
    }

    public static List<String> utf16(int count) {
        List<String> values = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            values.add("user-" + i + "-€");
        }

        return values;
    }
}
~~~

Hai tập dữ liệu nên có độ dài và cấu trúc tương đương để so sánh có ý nghĩa. Khi cần so sánh chính xác hơn, kiểm soát cả số lượng code unit, số object, độ dài và cách tạo chuỗi.

### 10.2. Dùng Java Object Layout (JOL)

JOL giúp quan sát layout object trên JVM cụ thể:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

String value = "Hello";

System.out.println(ClassLayout.parseInstance(value).toPrintable());
System.out.println(GraphLayout.parseInstance(value).toFootprint());
~~~

ClassLayout cho biết layout object String. GraphLayout có thể giúp xem object graph được tham chiếu, bao gồm backing array.

Kết quả phụ thuộc JDK, VM flags, compressed references, object alignment và kiến trúc. JOL là công cụ quan sát layout runtime, không phải đặc tả về kích thước cố định cho mọi máy.

### 10.3. Dùng heap histogram và heap dump

Có thể lấy histogram từ tiến trình đang chạy:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram cho biết số lượng instance và dung lượng theo class. Nó có thể giúp xác định số lượng String hoặc mảng byte/char lớn, nhưng không cho biết đầy đủ nội dung từng chuỗi hay nguyên nhân giữ object.

Khi cần phân tích sâu hơn:

~~~bash
jcmd <pid> GC.heap_dump /tmp/strings.hprof
~~~

Mở heap dump bằng công cụ như Eclipse MAT để xem:

- Số lượng String.
- Số lượng và dung lượng backing array.
- Retained heap của cache hoặc collection chứa String.
- Đường dẫn tới GC roots.
- Các object giữ nhiều chuỗi trùng lặp.

Heap dump có thể chứa dữ liệu nhạy cảm của ứng dụng và có thể làm tiến trình tạm dừng; cần tuân thủ quy trình vận hành phù hợp.

### 10.4. Dùng Java Flight Recorder

JFR giúp xem allocation và hoạt động runtime theo thời gian:

~~~bash
jcmd <pid> JFR.start name=string-study settings=profile duration=60s filename=/tmp/string-study.jfr
~~~

Sau khi ghi, xem tổng quan:

~~~bash
jfr summary /tmp/string-study.jfr
~~~

Trong JDK Mission Control hoặc công cụ đọc JFR tương ứng, xem allocation pressure, nơi cấp phát, GC và các sự kiện liên quan. JFR không tự cho biết coder nội bộ của mọi String; nó giúp hiểu khi nào và ở đâu ứng dụng tạo nhiều chuỗi.

### 10.5. Benchmark bằng JMH

Khi so sánh hiệu năng, dùng JMH thay cho đo bằng System.nanoTime() trong một vòng lặp đơn giản. Benchmark cần:

- Warmup để JIT đạt trạng thái ổn định.
- Nhiều fork để giảm ảnh hưởng trạng thái JVM trước đó.
- Kiểm soát input và tránh dead-code elimination.
- Đo cả thời gian và allocation khi phù hợp.
- Chạy cùng JDK, cùng phần cứng và cùng cấu hình heap/GC.
- Tách workload Latin-1 và UTF-16.
- So sánh bật/tắt Compact Strings trong các JVM riêng biệt nếu cần.

Không dùng một benchmark chỉ nối chuỗi làm đại diện cho mọi thao tác String. Ứng dụng thực tế có thể chủ yếu đọc, so sánh, parse, tìm kiếm hoặc giữ chuỗi trong cache.

## 11. Tình huống thực tế: ứng dụng server giữ nhiều String

Giả sử một dịch vụ Java giữ hàng triệu key, header, tên người dùng, URL và thông điệp. Heap tăng nhanh dù mỗi bản ghi nghiệp vụ có vẻ nhỏ.

Quy trình điều tra:

1. Dùng metric để xác định heap used và xu hướng sau GC.
2. Lấy class histogram để xem String, byte[] và các collection nào chiếm nhiều.
3. Tạo heap dump để tìm cache, map hoặc object graph đang giữ String.
4. Kiểm tra nguồn dữ liệu: tỷ lệ ASCII/Latin-1, ký tự ngoài Latin-1 và chuỗi trùng lặp.
5. Dùng JFR để xác định allocation site tạo nhiều String.
6. Đánh giá Compact Strings đang bật hay tắt trên đúng tiến trình.
7. Kiểm tra khả năng tối ưu vòng đời cache, tránh tạo chuỗi trung gian hoặc xử lý dữ liệu theo stream.
8. Dùng benchmark đại diện để xác nhận thay đổi có cải thiện heap hoặc CPU.

Nếu dữ liệu chủ yếu là ASCII/Latin-1 và Compact Strings bị tắt, bật lại flag mặc định có thể giảm footprint. Nhưng nếu heap chủ yếu bị chiếm bởi object khác, hoặc chuỗi đã dùng UTF-16 do chứa nhiều ký tự ngoài Latin-1, Compact Strings có thể không giải quyết được vấn đề chính.

### Phân biệt memory footprint với memory leak

Compact Strings làm giảm dung lượng lưu trữ cho một số String. Nó không giải quyết memory leak do tham chiếu còn tồn tại.

Ví dụ, một static map giữ tất cả request key từ lúc ứng dụng khởi động. Dù mỗi key dùng Latin-1 và payload nhỏ hơn, số lượng key vẫn tăng không giới hạn. Cần sửa chính sách cache hoặc vòng đời dữ liệu.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Compact Strings lưu mọi String bằng UTF-8. | HotSpot dùng Latin-1 hoặc UTF-16 cho biểu diễn nội bộ; UTF-8 thường là encoding bên ngoài. |
| JDK 9 làm thay đổi String.length(). | length() vẫn đếm UTF-16 code unit. |
| Một String chứa tiếng Anh luôn chiếm đúng một nửa tổng object size. | Payload có thể giảm một nửa; object header, array header, reference và alignment vẫn tồn tại. |
| Chỉ ký tự ASCII mới dùng được Latin-1. | Latin-1 gồm U+0000 tới U+00FF, rộng hơn ASCII. |
| Một chuỗi có một ký tự ngoài Latin-1 chỉ dùng UTF-16 cho ký tự đó. | Toàn bộ chuỗi cần coder UTF-16 trong mô hình Compact Strings. |
| Emoji có length() bằng 1. | Nhiều emoji ngoài BMP dùng hai UTF-16 code unit; length() thường trả 2 cho một code point như vậy. |
| getBytes(UTF_8).length là kích thước String trong heap. | Đó là số byte sau khi mã hóa UTF-8 để trao đổi hoặc lưu trữ bên ngoài. |
| Compact Strings thay thế String Pool. | Compact Strings tối ưu payload; String Pool canonical hóa tham chiếu. |
| String Deduplication và Compact Strings là cùng một cơ chế. | Deduplication chia sẻ backing storage giữa chuỗi trùng nội dung; Compact Strings chọn encoding gọn hơn cho từng chuỗi. |
| Compact Strings luôn làm mọi thao tác nhanh hơn. | Kết quả CPU phụ thuộc workload, JIT, coder và implementation; cần đo. |
| Tắt Compact Strings là cách chữa mọi lỗi Unicode. | Đây là tùy chọn biểu diễn/hiệu năng, không sửa lỗi charset, normalization hoặc xử lý code point. |

## 13. Bài tập tự kiểm tra

### Bài 1: Xác định coder phù hợp

Xét các chuỗi:

~~~java
String a = "Java-21";
String b = "café";
String c = "Price €";
String d = "🙂";
~~~

**Câu hỏi:** Chuỗi nào có thể dùng biểu diễn Latin-1 trong HotSpot Compact Strings? Chuỗi nào cần UTF-16? Giải thích theo phạm vi Unicode.

**Gợi ý:** Latin-1 bao phủ U+0000 tới U+00FF. Euro và emoji nằm ngoài phạm vi này.

### Bài 2: Tính dung lượng payload

Một tập có 500.000 chuỗi, mỗi chuỗi có 32 code unit và tất cả thuộc Latin-1.

**Câu hỏi:** Payload theo mô hình char[] hai byte mỗi code unit là bao nhiêu? Payload theo Compact Strings Latin-1 là bao nhiêu? Vì sao tổng heap thực tế không giảm chính xác một nửa?

**Gợi ý:** Tính riêng payload của mảng, sau đó xét header, reference và alignment.

### Bài 3: Phân biệt length và code point

~~~java
String value = "A🙂B";
System.out.println(value.length());
System.out.println(value.codePointCount(0, value.length()));
~~~

**Câu hỏi:** Hai kết quả khác nhau thế nào và vì sao?

**Gợi ý:** Emoji ngoài BMP được biểu diễn bằng một surrogate pair trong UTF-16.

### Bài 4: UTF-8 bên ngoài, Compact Strings bên trong

Một ứng dụng đọc file UTF-8 chứa chuỗi café rồi gọi getBytes(UTF_8) để ghi lại.

**Câu hỏi:** UTF-8 được dùng ở bước nào? String trong heap có thể dùng coder nào? Vì sao số byte UTF-8 không cho biết footprint nội bộ?

**Gợi ý:** Phân biệt giải mã byte input, biểu diễn String và mã hóa byte output.

### Bài 5: Phân biệt ba cơ chế tối ưu

Một ứng dụng có nhiều String trùng nội dung, phần lớn là ASCII.

**Câu hỏi:** Compact Strings, String.intern() và String Deduplication giải quyết những vấn đề gì? Chúng có thể phối hợp ra sao?

**Gợi ý:** Một cơ chế tối ưu encoding, một cơ chế canonical reference, một cơ chế chia sẻ backing storage.

### Bài 6: Đo workload thực tế

Một service có heap tăng liên tục và nhiều String trong histogram.

**Câu hỏi:** Hãy xây dựng quy trình kết hợp GC metrics, class histogram, heap dump, JFR và benchmark để xác định Compact Strings có tác động đáng kể hay memory leak mới là nguyên nhân chính.

**Gợi ý:** Xem retained heap và đường dẫn GC roots, không chỉ số lượng String.

## 14. Ghi nhớ khi phân tích Compact Strings

Khi đánh giá biểu diễn chuỗi, hãy phân biệt bốn lớp thông tin:

1. **Nội dung Unicode:** code point và cách biểu diễn UTF-16 code unit.
2. **Encoding bên ngoài:** UTF-8 hoặc charset dùng khi đọc file, ghi file và truyền dữ liệu.
3. **Biểu diễn nội bộ:** Latin-1 hoặc UTF-16 trong HotSpot Compact Strings.
4. **Footprint runtime:** kích thước String, backing array, object graph, retained heap và allocation rate.

Compact Strings giảm payload của các String có thể biểu diễn bằng Latin-1, nhưng không thay đổi API String, ngữ nghĩa Unicode hoặc charset bên ngoài. Muốn biết lợi ích thực tế, hãy kiểm tra phiên bản và cấu hình JVM, đo phân bố dữ liệu, quan sát heap và benchmark workload đại diện. Khi điều tra memory pressure, đồng thời xem vòng đời tham chiếu và retained heap vì giảm kích thước một object không thể sửa một cache tăng không giới hạn.

