# Căn chỉnh đối tượng và chi phí của kiểu dữ liệu, mảng, boxing

Trong Java, hai biến có cùng giá trị logic có thể tiêu thụ lượng bộ nhớ rất khác nhau. Một mảng int lưu các giá trị nguyên liên tiếp trong một vùng dữ liệu; một mảng Integer lưu tham chiếu tới nhiều object wrapper; một List<Integer> còn có cấu trúc collection và tham chiếu bổ sung. Khi số phần tử lớn, khác biệt này ảnh hưởng đến footprint bộ nhớ, tốc độ truy cập, lượng cấp phát và áp lực garbage collector.

JVM cũng cần căn chỉnh object và array theo yêu cầu của implementation. Một object thường gồm header, các field và padding để kích thước cuối phù hợp với alignment. Kích thước header, cách sắp xếp field, độ rộng tham chiếu và mức căn chỉnh không được Java Language Specification cố định cho mọi JVM. Vì vậy, cần phân biệt quy tắc ngôn ngữ với bố cục cụ thể của HotSpot và đo trên đúng JDK, kiến trúc cùng các cờ đang chạy.

Bài học này tập trung vào cách ước lượng và đo chi phí của object, primitive, array và boxing; từ đó chọn biểu diễn dữ liệu phù hợp với workload.

## 1. Giá trị Java và cách JVM lưu trữ

Java có hai nhóm kiểu dữ liệu cơ bản:

- **Primitive types:** boolean, byte, char, short, int, long, float và double. Biến primitive chứa giá trị theo kiểu tương ứng.
- **Reference types:** class, interface, array, enum, record và các kiểu tham chiếu khác. Biến reference chứa tham chiếu tới object hoặc giá trị null.

Ví dụ:

~~~java
int count = 10;
Integer boxedCount = 10;

int[] primitiveValues = {1, 2, 3};
Integer[] boxedValues = {1, 2, 3};
~~~

Trong ví dụ:

- count chứa giá trị int trực tiếp.
- boxedCount chứa tham chiếu tới một object Integer.
- primitiveValues tham chiếu tới một array chứa các giá trị int liên tiếp.
- boxedValues tham chiếu tới một array chứa các tham chiếu Integer; mỗi phần tử có thể trỏ tới một wrapper object hoặc là null.

Một biến reference không chứa toàn bộ object. Độ rộng của tham chiếu cũng không nhất thiết bằng 8 byte chỉ vì JVM chạy trên hệ điều hành 64-bit. HotSpot có thể dùng compressed ordinary object pointers (compressed oops), nhờ đó nhiều tham chiếu heap được biểu diễn bằng 32 bit.

## 2. Object layout: header, fields và padding

Ở mức triển khai, một object thường có ba phần:

1. **Object header:** metadata cần cho JVM, thường gồm mark word và tham chiếu tới class metadata.
2. **Instance fields:** các field của class và phần kế thừa từ superclass.
3. **Padding:** byte đệm để kích thước object đáp ứng yêu cầu alignment.

Có thể hình dung:

~~~text
+-------------------------------+
| Object header                 |
+-------------------------------+
| Instance field                |
+-------------------------------+
| Instance field                |
+-------------------------------+
| Padding (nếu cần)             |
+-------------------------------+
~~~

### 2.1. Header trong HotSpot

Với cấu hình HotSpot 64-bit truyền thống dùng compressed class pointers, một header thường có:

| Thành phần | Kích thước minh họa | Vai trò |
|---|---:|---|
| Mark word | 8 byte | Thông tin trạng thái object, lock, identity hash code và dữ liệu quản lý khác |
| Compressed class pointer | 4 byte | Tham chiếu tới metadata mô tả class |
| Tổng | 12 byte | Header object điển hình trong cấu hình này |

Nếu compressed class pointers không được dùng, phần class pointer thường rộng hơn. Một số phiên bản hoặc cấu hình HotSpot có thể dùng định dạng header khác, bao gồm các chế độ compact object headers. Vì vậy, 12 byte không phải cam kết của Java và cũng không đúng cho mọi HotSpot.

Mark word có thể mang nhiều loại thông tin tùy trạng thái object và collector/runtime. Không nên dựa vào cách diễn giải từng bit như một API ổn định.

### 2.2. Alignment và kích thước cuối cùng

HotSpot thường căn chỉnh object theo bội số của một giá trị gọi là ObjectAlignmentInBytes. Giá trị mặc định phổ biến là 8 byte, nhưng có thể thay đổi theo JVM, phiên bản và cấu hình.

Công thức ước lượng:

~~~text
Kích thước object
  = làm tròn lên theo alignment
    (header + vùng field + padding nội bộ nếu có)
~~~

Ví dụ minh họa với header 12 byte và alignment 8 byte:

| Thành phần | Kích thước trước khi làm tròn | Kích thước object sau alignment |
|---|---:|---:|
| Object rỗng | 12 byte | 16 byte |
| Object có một int | 12 + 4 = 16 byte | 16 byte |
| Object có một long | 12 + 8 = 20 byte | 24 byte |
| Object có hai long | 12 + 16 = 28 byte | 32 byte |

Đây là mô hình tính gần đúng cho một cấu hình HotSpot cụ thể. Field layout thực tế, header format, compressed pointers và alignment có thể làm kết quả thay đổi. Hãy đo thay vì đưa các con số này thành hằng số trong code.

### 2.3. Field không nhất thiết nằm theo thứ tự khai báo

Mã nguồn:

~~~java
class Sample {
    byte flag;
    long timestamp;
    int count;
    Object owner;
}
~~~

không bảo đảm các field được đặt liên tiếp theo đúng thứ tự trên trong object. JVM có thể sắp xếp lại field để đáp ứng alignment, tối ưu khoảng trống hoặc tuân thủ các ràng buộc của implementation.

Field của superclass cũng ảnh hưởng tới layout của subclass. Do đó, cộng kích thước field theo thứ tự source rồi kết luận object chiếm đúng tổng đó thường không chính xác.

Ngoài ra, các field static không phải instance field nằm trong mỗi object. Trên HotSpot hiện đại, giá trị static được gắn với class mirror trên heap, trong khi metadata mô tả field được quản lý riêng. Cách triển khai này không nên được suy rộng thành yêu cầu của mọi JVM.

## 3. Compressed references và ảnh hưởng đến footprint

Trên JVM 64-bit, một tham chiếu object có thể được biểu diễn bằng 8 byte hoặc, khi compressed oops được bật và điều kiện runtime phù hợp, bằng 4 byte đã mã hóa.

| Cấu hình tham chiếu | Độ rộng tham chiếu thường gặp |
|---|---:|
| Compressed oops | 4 byte |
| Tham chiếu không nén trên JVM 64-bit | 8 byte |

Compressed oops giúp giảm kích thước reference trong object và array, từ đó giảm footprint và lượng dữ liệu GC phải duyệt. JVM giải mã giá trị tham chiếu thành địa chỉ heap khi cần.

Việc dùng compressed oops phụ thuộc heap range, alignment, JVM và cờ runtime. Không nên giả định cứ chạy 64-bit là mọi reference luôn 8 byte hoặc luôn 4 byte.

Có thể xem các cờ liên quan trên HotSpot:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Tìm các giá trị như:

~~~text
UseCompressedOops
UseCompressedClassPointers
ObjectAlignmentInBytes
~~~

Với một tiến trình đang chạy, có thể dùng:

~~~shell
jcmd <pid> VM.flags
~~~

Các cờ và giá trị thực tế phụ thuộc phiên bản, nhà cung cấp và cấu hình JVM. Nếu thay đổi alignment hoặc tắt compressed pointers, hãy đo lại cả footprint, heap range và hiệu năng; không nên thay chỉ vì một object riêng lẻ trông nhỏ hơn.

## 4. Primitive field và chi phí của từng kiểu

Kích thước giá trị primitive theo mô hình Java thường được mô tả như sau:

| Kiểu | Độ rộng giá trị thường dùng |
|---|---:|
| boolean | 1 byte khi lưu trong field/array trên HotSpot phổ biến; đặc tả không buộc mọi implementation dùng đúng một cách biểu diễn |
| byte | 1 byte |
| char | 2 byte |
| short | 2 byte |
| int | 4 byte |
| float | 4 byte |
| long | 8 byte |
| double | 8 byte |

Các con số trên giúp ước lượng dữ liệu primitive, nhưng không phải toàn bộ kích thước object. Header, alignment, padding và cách JVM bố trí field vẫn cần được tính đến.

### 4.1. Kiểu lớn hơn không phải lúc nào cũng chậm hơn

Không nên chọn byte thay int chỉ vì byte nhỏ hơn. JVM thường thực hiện phép toán số nguyên trên operand stack theo nhóm int; byte và short thường được mở rộng khi tính toán. Kiểu nhỏ hơn có thể giảm kích thước array, nhưng có thể tăng chi phí chuyển kiểu hoặc làm code phức tạp.

Hãy chọn kiểu theo miền giá trị và ngữ nghĩa trước, sau đó đo hiệu năng và footprint trên dữ liệu thực. Ví dụ, byte phù hợp với dữ liệu luôn nằm trong miền nhỏ và cần lưu trữ dày đặc; int thường phù hợp cho bộ đếm, chỉ số và phép toán số nguyên thông thường.

### 4.2. Boolean array và bit set

Một boolean[] thường dùng khoảng một byte cho mỗi phần tử trên HotSpot, không phải một bit. Nếu cần lưu hàng triệu cờ boolean, BitSet có thể biểu diễn nhiều cờ trong các word bit và giảm footprint đáng kể.

~~~java
boolean[] flags = new boolean[1_000_000];

java.util.BitSet compactFlags = new java.util.BitSet(1_000_000);
compactFlags.set(10);
boolean enabled = compactFlags.get(10);
~~~

BitSet có chi phí thao tác bit và quản lý backing storage; nó phù hợp khi dữ liệu chủ yếu là tập cờ. Nếu cần truy cập độc lập theo object hoặc cần semantics khác, hãy cân nhắc trade-off trước khi thay.

## 5. Array layout và chi phí của mảng

Array trong Java cũng là object. Một array thường có header, trường length, vùng phần tử và padding cuối theo alignment.

### 5.1. Primitive array

Với primitive array, các phần tử được lưu liên tiếp trong vùng dữ liệu của array:

~~~java
int[] ids = new int[1_000_000];
long[] timestamps = new long[1_000_000];
byte[] payload = new byte[1_000_000];
~~~

Ước lượng phần dữ liệu phần tử:

| Array | Dữ liệu phần tử cho 1.000.000 phần tử |
|---|---:|
| byte[] | khoảng 1 MB |
| short[] | khoảng 2 MB |
| char[] | khoảng 2 MB |
| int[] | khoảng 4 MB |
| float[] | khoảng 4 MB |
| long[] | khoảng 8 MB |
| double[] | khoảng 8 MB |

Các con số không bao gồm array header và padding. Với array lớn, phần header thường nhỏ so với vùng phần tử; với array rất nhỏ, header và alignment có thể chiếm tỷ lệ đáng kể.

### 5.2. Reference array

Một Integer[] không chứa trực tiếp các giá trị int. Nó chứa các reference tới Integer object:

~~~java
Integer[] values = new Integer[1_000_000];
~~~

Nếu compressed oops đang bật, phần tử reference có thể dùng 4 byte; nếu không, thường là 8 byte. Mỗi phần tử cũng có thể là null.

Khi array chứa một triệu wrapper object riêng biệt, chi phí gồm:

- Header và vùng reference của Integer[].
- Header và field value của từng Integer object.
- Padding của từng wrapper theo alignment.
- Chi phí GC khi phải theo dõi nhiều object riêng.

Đây là lý do reference array có thể tốn nhiều bộ nhớ hơn primitive array rất nhiều.

### 5.3. Mảng nhiều chiều

Java không có một khối mảng nhiều chiều phẳng theo mặc định. Ví dụ:

~~~java
int[][] matrix = new int[1000][1000];
~~~

được triển khai như một array ngoài chứa các reference tới những int[] con. Có một object array ngoài và nhiều array con. Các array con có thể không nằm liền nhau trong heap.

Một biểu diễn phẳng:

~~~java
int[] flat = new int[1000 * 1000];

int value = flat[row * 1000 + column];
~~~

có thể giảm số object và pointer chasing, tăng locality khi duyệt tuần tự. Đổi lại, code phải tự tính chỉ số và quản lý kích thước hàng/cột. Nếu ma trận có hàng độ dài khác nhau hoặc cần thay đổi cấu trúc linh hoạt, int[][] có thể dễ dùng hơn.

## 6. Boxing và unboxing

Boxing là chuyển primitive thành wrapper object. Unboxing là lấy giá trị primitive từ wrapper.

~~~java
int primitive = 42;
Integer boxed = primitive;       // boxing
int restored = boxed;            // unboxing
~~~

Compiler thường biểu diễn boxing bằng lời gọi factory như Integer.valueOf và unboxing bằng intValue. Ví dụ:

~~~java
Integer boxed = Integer.valueOf(42);
int primitive = boxed.intValue();
~~~

Vì wrapper là object, boxing có thể tạo allocation và tăng áp lực GC. Tuy nhiên, không phải mọi phép boxing đều tạo object mới; wrapper có thể được tái sử dụng từ cache.

### 6.1. Wrapper cache

Java bảo đảm một số kết quả boxing được dùng chung trong những miền giá trị nhất định. Với các kiểu thường gặp:

| Wrapper | Miền cache phổ biến hoặc được bảo đảm |
|---|---|
| Boolean | true và false |
| Byte | Toàn bộ miền byte |
| Short | -128 đến 127 |
| Integer | -128 đến 127 |
| Long | -128 đến 127 |
| Character | 0 đến 127 |
| Float, Double | Không có miền cache boxing được Java bảo đảm |

JLS quy định identity cho một số kết quả boxing của constant expression trong các miền giá trị cụ thể. HotSpot thường có thể cache thêm giá trị Integer theo cấu hình, nhưng không nên dựa vào phần mở rộng ngoài bảo đảm của Java nếu code cần tính di động.

Ví dụ:

~~~java
Integer a = 100;
Integer b = 100;
System.out.println(a == b); // true theo bảo đảm boxing cache

Integer x = 1000;
Integer y = 1000;
System.out.println(x == y); // không được bảo đảm true
~~~

Không dùng == để so sánh giá trị của wrapper. Dùng equals hoặc chuyển sang primitive khi phù hợp:

~~~java
boolean sameValue = x.equals(y);
~~~

Cần nhớ rằng unboxing một reference null sẽ ném NullPointerException:

~~~java
Integer count = null;
int value = count; // NullPointerException
~~~

### 6.2. Boxing trong collection

Các collection tổng quát như List<T> làm việc với reference type. Vì vậy, khi dùng List<Integer>, một giá trị int được boxing để lưu vào list và unboxing khi lấy ra dùng như int.

~~~java
java.util.List<Integer> numbers = new java.util.ArrayList<>();

numbers.add(10);          // boxing
int first = numbers.get(0); // unboxing
~~~

Ngoài wrapper object, ArrayList còn có object list và backing Object[] chứa các reference. Nếu dùng LinkedList, mỗi phần tử còn cần node object với các liên kết. Do đó, collection của wrapper có chi phí lớn hơn nhiều so với một primitive array chứa cùng số lượng giá trị.

Nếu workload cần lưu số lượng lớn giá trị primitive, cân nhắc primitive array hoặc thư viện collection chuyên biệt cho primitive. Các API collection chuẩn kiểu generic không tự biến List<Integer> thành mảng int[].

## 7. Ước lượng chi phí: int[] so với Integer[]

Giả sử lưu một triệu số nguyên khác nhau, mỗi số lớn hơn miền cache Integer mặc định.

Với cấu hình minh họa HotSpot 64-bit dùng compressed oops, compressed class pointers và alignment 8 byte:

- int[] có khoảng 4 byte dữ liệu cho mỗi phần tử, cộng header và padding của array.
- Integer[] có khoảng 4 byte reference cho mỗi phần tử, cộng header array.
- Mỗi Integer object có header, một field int và padding; trong cấu hình ví dụ có thể chiếm khoảng 16 byte.

Ước lượng:

| Biểu diễn | Chi phí gần đúng |
|---|---:|
| int[1.000.000] | khoảng 4 MB + array header |
| Integer[1.000.000] reference array | khoảng 4 MB + array header |
| 1.000.000 Integer object | khoảng 16 MB |
| Tổng Integer[] và wrapper objects | khoảng 20 MB + header nhỏ |

Với giả định này, Integer[] có thể dùng khoảng năm lần bộ nhớ của int[] cho cùng một triệu giá trị. Con số thực tế thay đổi theo compressed oops, object header, alignment, cache, số wrapper object được chia sẻ và cách JVM tối ưu allocation.

Nếu các phần tử nằm trong miền cache, nhiều reference có thể cùng trỏ tới một wrapper object. Nếu array chứa null hoặc lặp lại cùng một wrapper, số object riêng sẽ giảm. Ngược lại, nếu dùng collection có node hoặc thêm nhiều lớp wrapper, footprint có thể tăng hơn nữa.

Đây là ước lượng để hiểu thứ tự chi phí, không phải phép đo cho mọi JVM.

## 8. Boxing có luôn tạo allocation không?

Không. Source code có thể chứa boxing nhưng JIT có thể loại bỏ một số allocation tạm thời nếu object không thoát khỏi phạm vi có thể phân tích. HotSpot có thể dùng escape analysis và scalar replacement để tối ưu object không cần tồn tại như một object heap thực sự.

Ví dụ:

~~~java
static int add(Integer value) {
    return value + 1;
}
~~~

Nếu lời gọi được tối ưu và wrapper không thoát, JIT có thể loại bỏ allocation trung gian trong một số tình huống. Nhưng nếu wrapper được lưu vào collection, trả về cho caller hoặc được giữ bởi một field sống lâu, object có thể escape và cần tồn tại.

Vì vậy:

- Không kết luận mọi boxing đều cấp phát object.
- Không giả định JIT luôn loại bỏ boxing.
- Hãy đo allocation rate và GC trên workload thật.
- Dùng primitive ngay từ đầu khi mô hình dữ liệu tự nhiên là primitive và cần lưu lượng lớn.

### 8.1. Ví dụ accumulator

Cách viết có boxing:

~~~java
Integer total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}
~~~

Phép += tương đương với unbox, cộng rồi box lại. Cache có thể tái sử dụng một số giá trị nhỏ; các giá trị lớn có thể dẫn tới wrapper allocation nếu không được tối ưu.

Cách dùng primitive:

~~~java
int total = 0;

for (int i = 0; i < 1_000_000; i++) {
    total += i;
}
~~~

Cách thứ hai tránh wrapper ở accumulator và diễn đạt đúng kiểu dữ liệu cần tính toán. Với dữ liệu có thể vượt miền int, hãy chọn long hoặc kiểu phù hợp để tránh overflow; không nên đổi kiểu chỉ vì muốn giảm một vài byte.

## 9. Pointer chasing, locality và chi phí GC

Footprint không phải yếu tố duy nhất. Cách dữ liệu được bố trí ảnh hưởng tới cache locality và số lần dereference.

So sánh:

~~~java
int[] values;
~~~

với:

~~~java
Integer[] values;
~~~

Khi duyệt int[], CPU đọc các giá trị liên tiếp từ một vùng dữ liệu. Khi duyệt Integer[], CPU đọc reference rồi phải truy cập wrapper object ở vị trí khác trong heap. Điều này tạo thêm bước dereference và có thể gây cache miss.

Các hệ quả thường gặp:

- Primitive array có locality tốt cho xử lý tuần tự.
- Object graph lớn tạo nhiều pointer chasing.
- Nhiều object nhỏ làm tăng chi phí allocation và công việc của GC.
- Reference array cần GC quét các slot reference để tìm object được giữ sống.
- Primitive array chứa dữ liệu thuần không cần GC theo dõi từng phần tử như reference.

Không phải mọi workload đều bị giới hạn bởi memory locality. Nếu thao tác chủ yếu chờ I/O, truy cập database hoặc thực hiện phép tính nặng, thay Integer[] bằng int[] có thể không cải thiện đáng kể thời gian tổng thể. Hãy đo bottleneck trước khi tối ưu.

## 10. False sharing và căn chỉnh theo cache line

Object alignment trong JVM thường nói về ranh giới byte mà object bắt đầu và kích thước object được làm tròn. CPU cache line là khái niệm phần cứng khác; nhiều CPU hiện đại dùng cache line 64 byte, nhưng kích thước chính xác phụ thuộc kiến trúc.

**False sharing** xảy ra khi hai thread cập nhật các biến khác nhau nhưng dữ liệu của chúng nằm trong cùng cache line. CPU cache coherence có thể khiến các cache line liên tục bị chuyển quyền sở hữu giữa core, làm hiệu năng giảm dù các thread không ghi cùng một biến logic.

Ví dụ, hai bộ đếm độc lập được đặt gần nhau trong cùng object hoặc trong các object gần nhau có thể rơi vào cùng cache line. Đây là vấn đề về bố trí dữ liệu thực tế, không thể kết luận chỉ từ thứ tự field trong source.

Một số hướng xử lý:

- Đo bằng benchmark đa luồng để xác nhận false sharing.
- Tách dữ liệu ghi thường xuyên của các thread.
- Dùng cấu trúc dữ liệu có partition theo thread.
- Cân nhắc padding hoặc cơ chế @Contended của HotSpot khi đã chứng minh vấn đề và chấp nhận phụ thuộc implementation.

@Contended là cơ chế đặc thù của HotSpot, không phải API Java portable. Cách bật và phạm vi áp dụng phụ thuộc phiên bản JVM, có thể cần cờ như -XX:-RestrictContended. Không nên thêm padding hoặc dùng internal annotation theo phỏng đoán vì nó làm tăng footprint và có thể gây tác động ngược.

## 11. Đo object layout thay vì đoán

### 11.1. Java Object Layout (JOL)

JOL là công cụ của OpenJDK dùng để quan sát object layout của JVM đang chạy. Nó giúp xem header, field offset, padding, alignment và footprint của object graph.

Ví dụ:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class LayoutDemo {
    static class RecordLike {
        byte flag;
        int count;
        long timestamp;
        Object reference;
    }

    public static void main(String[] args) {
        RecordLike value = new RecordLike();

        System.out.println(ClassLayout.parseInstance(value).toPrintable());

        Object[] graph = {
            value,
            Integer.valueOf(1000),
            new int[10]
        };

        System.out.println(GraphLayout.parseInstance(graph).toFootprint());
    }
}
~~~

Integer.valueOf(1000) dùng API boxing thông thường; object có được tái sử dụng hay không phụ thuộc cache/runtime và không nên được dùng để suy ra identity.

Với JOL, có thể dùng ClassLayout để xem shallow layout của một object và GraphLayout để xem footprint của object graph có thể truy cập từ root. Kết quả phụ thuộc JVM, flags, kiến trúc và trạng thái object.

JOL cần được thêm vào classpath như một thư viện công cụ. Không nên đưa JOL vào production runtime nếu chỉ cần đo trong môi trường thử nghiệm.

### 11.2. Instrumentation.getObjectSize

Java agent có thể lấy Instrumentation từ premain rồi gọi:

~~~java
long shallowSize = instrumentation.getObjectSize(object);
~~~

Đây là ước lượng kích thước object nông (shallow size), không bao gồm toàn bộ object graph mà object tham chiếu tới. Giá trị cũng không phải cam kết chính xác, portable giữa JVM.

Không dùng getObjectSize để suy ra tổng bộ nhớ của một collection nếu chưa tính các object được tham chiếu, array backing storage và object phụ trợ.

### 11.3. Heap dump và profiler

Heap dump giúp xem object nào đang sống, số lượng wrapper, array, collection và đường tham chiếu giữ chúng. Nó hữu ích để tìm object retention và phân tích object graph.

JFR hoặc profiler có thể cho biết allocation rate, class nào cấp phát nhiều object, allocation stack và thời gian GC. Những dữ liệu này giúp trả lời câu hỏi chi phí boxing có thực sự đáng kể trong workload hay không.

Dùng các công cụ theo đúng mục tiêu:

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Field nằm ở offset nào, object có padding không? | JOL ClassLayout |
| Một object graph chiếm bao nhiêu shallow/deep footprint? | JOL GraphLayout hoặc heap dump |
| Tiến trình cấp phát wrapper nào nhiều? | JFR allocation events hoặc profiler |
| Object nào đang giữ bộ nhớ? | Heap dump và dominator tree |
| Cấu hình compressed oops/alignment là gì? | jcmd VM.flags hoặc PrintFlagsFinal |
| Tối ưu có cải thiện throughput/latency không? | JMH hoặc benchmark đại diện |

## 12. Benchmark chi phí boxing một cách đáng tin cậy

Không nên so sánh hai đoạn code bằng cách chạy một lần và đo System.nanoTime. JIT warmup, dead-code elimination, escape analysis, GC và biến động hệ thống có thể làm kết quả sai lệch.

Dùng JMH để:

- Warmup JVM trước khi đo.
- Lặp nhiều iteration và fork process khi cần.
- Tránh kết quả bị loại bỏ bằng cách trả về hoặc tiêu thụ kết quả.
- Dùng profiler GC để xem allocation rate và bytes/op.
- Giữ dữ liệu và workload tương đương giữa các biến thể.

Ví dụ benchmark khung:

~~~java
@Benchmark
public long sumPrimitive() {
    long sum = 0;
    for (int value : primitiveValues) {
        sum += value;
    }
    return sum;
}

@Benchmark
public long sumBoxed() {
    long sum = 0;
    for (Integer value : boxedValues) {
        sum += value;
    }
    return sum;
}
~~~

Benchmark này đo cả khác biệt representation và chi phí truy cập dữ liệu. Để cô lập boxing khi cấp phát, cần thêm benchmark tạo dữ liệu riêng và đo allocation. Đừng trộn thời gian khởi tạo mảng vào benchmark đọc dữ liệu nếu mục tiêu chỉ là đo traversal.

Có thể dùng JMH GC profiler để quan sát allocation:

~~~shell
java -jar benchmarks.jar -prof gc
~~~

Hãy chạy trên đúng JDK và cấu hình tương tự production. Ghi lại heap size, GC, CPU, compressed oops, alignment và dữ liệu đầu vào để người khác có thể tái lập kết quả.

## 13. Chọn biểu diễn dữ liệu theo workload

| Nhu cầu | Biểu diễn nên cân nhắc | Lý do |
|---|---|---|
| Hàng triệu số nguyên liên tiếp | int[] hoặc long[] | Dữ liệu liên tục, ít object, locality tốt |
| Cờ boolean số lượng lớn | BitSet | Có thể lưu nhiều cờ trong một word bit |
| Có giá trị thiếu/null cho số nguyên | Integer[] hoặc model nullable phù hợp | Reference có thể là null; cần tính chi phí wrapper |
| Tính toán số học trong vòng lặp | Primitive local/field | Tránh boxing không cần thiết |
| Collection số nguyên lớn, truy cập tuần tự | Primitive collection chuyên biệt hoặc array | Giảm wrapper và pointer chasing |
| Dữ liệu object có hành vi riêng | Object model | Giữ encapsulation và ngữ nghĩa miền nghiệp vụ |
| Ma trận dày đặc, duyệt theo hàng | Mảng phẳng nếu phù hợp | Giảm số object con và tăng locality |
| Cập nhật độc lập từ nhiều thread | Cấu trúc partition hoặc padding đã đo kiểm | Giảm contention và false sharing khi có bằng chứng |

Không nên biến mọi model thành primitive array chỉ để giảm vài byte. Object giúp thể hiện invariant, hành vi, tính bất biến và ranh giới nghiệp vụ. Chỉ chuyển sang biểu diễn phẳng hoặc primitive-specialized khi footprint, allocation hoặc locality là bottleneck đã đo được.

## 14. Quy trình điều tra footprint bất thường

Khi một dịch vụ dùng bộ nhớ nhiều hơn dự kiến, có thể thực hiện theo trình tự:

1. Xác định loại dữ liệu chiếm nhiều: object, array, wrapper, collection hay buffer.
2. Dùng heap dump hoặc profiler để tìm class có số lượng instance lớn và đường tham chiếu giữ chúng.
3. Dùng JOL trên một số instance đại diện để đo layout thực tế.
4. Kiểm tra compressed oops, compressed class pointers và ObjectAlignmentInBytes bằng VM.flags.
5. So sánh primitive array với reference array hoặc collection đang dùng.
6. Kiểm tra boxing trong hot path, đặc biệt accumulator, map/list và API nhận wrapper.
7. Dùng JFR hoặc JMH để đo allocation rate, GC và throughput/latency.
8. Thử thay đổi representation trong một benchmark đại diện, rồi đo lại trên cùng cấu hình.
9. Đánh giá cả tính dễ bảo trì, null semantics, overflow và concurrency trước khi đưa tối ưu vào production.

Khi dùng heap dump, cần phân biệt shallow size và retained size. Shallow size là kích thước của object riêng nó; retained size là lượng bộ nhớ chỉ có thể được giải phóng nếu object đó không còn được giữ. Một array reference có thể có shallow size lớn, còn một cache hoặc collection có thể giữ cả graph rất lớn.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| JVM 64-bit luôn dùng reference 8 byte | HotSpot có thể dùng compressed oops 4 byte |
| Tổng kích thước field bằng object size | Còn header, alignment và padding |
| Field nằm đúng thứ tự khai báo | JVM có thể sắp xếp field theo layout implementation |
| int[] và Integer[] có footprint tương đương | Integer[] lưu reference và có thể giữ wrapper object riêng |
| Mỗi lần boxing luôn tạo object mới | Wrapper cache và JIT optimization có thể loại bỏ hoặc tái sử dụng allocation |
| == so sánh giá trị wrapper | == so sánh identity; dùng equals hoặc unbox để so sánh giá trị |
| Array hai chiều là một vùng liên tục | Java thường tạo array ngoài và các array con riêng |
| Object alignment chính là cache-line alignment | Hai khái niệm khác nhau; false sharing phụ thuộc bố trí và phần cứng |
| Heap dump thể hiện đầy đủ mọi native memory | Heap dump chủ yếu thể hiện object heap; Metaspace và native allocation cần công cụ bổ sung |
| Object nhỏ nhất luôn cho chương trình nhanh nhất | Locality, allocation rate, GC, CPU và thiết kế dữ liệu cùng ảnh hưởng hiệu năng |

## 16. Ghi nhớ

- Object thường gồm header, instance fields và padding; layout chính xác phụ thuộc JVM implementation.
- HotSpot có thể dùng compressed oops và compressed class pointers để giảm độ rộng tham chiếu.
- ObjectAlignmentInBytes điều khiển alignment của object trên HotSpot; nó khác cache-line size của CPU.
- Primitive array lưu giá trị trực tiếp và liên tục; reference array lưu tham chiếu tới object.
- Mảng nhiều chiều trong Java thường là array của các array con.
- Boxing chuyển primitive thành wrapper reference; unboxing có thể ném NullPointerException nếu reference null.
- Wrapper cache giúp tái sử dụng một số giá trị, nhưng không nên dựa vào identity ngoài bảo đảm của Java.
- JIT có thể loại bỏ allocation tạm thời qua escape analysis, nhưng object escape hoặc được lưu lâu dài thường phải tồn tại.
- Dùng JOL, heap dump, JFR và JMH để đo layout, footprint, allocation và hiệu năng trên runtime mục tiêu.
- Chọn primitive, array, wrapper hay object model theo workload, semantics và dữ liệu đo được.

Khi footprint tăng bất thường, hãy xác định số lượng object và cách chúng tham chiếu nhau trước khi thay đổi cấu trúc dữ liệu. So sánh layout, allocation rate và locality của các cách biểu diễn trên đúng JVM sẽ cho biết tối ưu nào có tác động thực tế.

