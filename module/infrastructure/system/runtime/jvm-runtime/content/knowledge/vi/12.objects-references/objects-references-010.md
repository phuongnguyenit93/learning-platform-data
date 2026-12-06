# Quan sát bố trí đối tượng bằng công cụ phù hợp với JVM đang dùng

Java không quy định một đối tượng phải có header bao nhiêu byte, các trường phải nằm theo thứ tự nào hay một tham chiếu luôn chiếm bao nhiêu byte. Những chi tiết đó thuộc về cách triển khai của JVM. Vì vậy, khi muốn biết một instance thực sự được bố trí ra sao, cần đo trên đúng runtime mà ứng dụng đang chạy.

Các công cụ phục vụ những câu hỏi khác nhau. **Java Object Layout (JOL)** giúp quan sát header, offset trường và padding của instance, đồng thời ước lượng footprint của đồ thị đối tượng. **Instrumentation** cung cấp một ước lượng shallow size qua API của JVM. **Heap dump** và công cụ như Eclipse Memory Analyzer (MAT) giúp tìm số lượng đối tượng, đường tham chiếu và retained size. **Java Flight Recorder (JFR)** cho biết ứng dụng cấp phát đối tượng ở đâu và với nhịp độ nào. Không có một con số duy nhất thay thế được tất cả các góc nhìn này.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao bố trí object phụ thuộc JVM, phiên bản, kiến trúc và cờ khởi chạy.
- Xác định runtime và các tùy chọn có ảnh hưởng đến object layout.
- Dùng JOL để xem header, offset trường, padding, shallow size và graph footprint.
- Phân biệt JOL với ước lượng kích thước qua Instrumentation.
- Dùng heap dump và MAT để phân tích số lượng, retained size và đường tham chiếu.
- Dùng JFR để tìm vị trí và tần suất cấp phát mà không nhầm allocation profile với kích thước object đang sống.
- Chọn công cụ theo câu hỏi cần trả lời và ghi nhận điều kiện đo để kết quả có thể so sánh.

## 1. Vì sao cần đo trên đúng JVM?

Đặc tả Java mô tả hành vi quan sát được của chương trình, nhưng không ấn định bố cục vật lý của object. Các chi tiết sau có thể khác nhau:

- Kích thước và cấu trúc object header.
- Kích thước tham chiếu đến object và con trỏ metadata lớp.
- Thuật toán sắp xếp trường instance.
- Căn chỉnh object và padding.
- Cách bố trí mảng và phần header riêng của mảng.
- Cách JVM lưu metadata lớp và dữ liệu static.

Ví dụ, trên một HotSpot 64-bit, Compressed Oops có thể cho phép một tham chiếu được biểu diễn bằng 4 byte. Một cấu hình khác có thể dùng tham chiếu 8 byte. Kích thước object vì thế có thể thay đổi dù mã nguồn Java không đổi.

Một số yếu tố thường ảnh hưởng đến kết quả:

| Yếu tố | Vì sao có ảnh hưởng |
|---|---|
| JVM implementation | HotSpot, OpenJ9 và các JVM khác có thể dùng layout và công cụ nội bộ khác nhau |
| JDK version | Header, thuật toán bố trí trường, GC và cơ chế runtime có thể thay đổi theo phiên bản |
| CPU architecture | Kích thước con trỏ máy, căn chỉnh và quy ước ABI có thể khác |
| Compressed Oops | Có thể thay đổi kích thước tham chiếu object |
| Compressed Class Pointers | Có thể thay đổi cách lưu con trỏ metadata lớp trong header |
| Object alignment | Ảnh hưởng số byte padding cuối object |
| Garbage collector và cờ VM | Có thể ảnh hưởng lựa chọn layout hoặc các cơ chế quản lý object |
| Class loader | Cùng tên lớp nhưng được định nghĩa bởi loader khác là hai lớp runtime khác nhau |

Không nên lấy một sơ đồ object trên Internet rồi áp dụng cho mọi tiến trình Java. Hãy xác định runtime trước, đo sau đó mới diễn giải kết quả.

## 2. Xác định JVM và cấu hình đang chạy

Trước khi đo, cần ghi lại ít nhất phiên bản Java, tên VM, nhà cung cấp, kiến trúc và các cờ liên quan đến bộ nhớ.

### 2.1. Xem thông tin từ chính tiến trình Java

Có thể in các system properties sau trong ứng dụng:

~~~java
public class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
        System.out.println("os.arch = " +
                System.getProperty("os.arch"));
        System.out.println("sun.arch.data.model = " +
                System.getProperty("sun.arch.data.model"));
    }
}
~~~

Các thuộc tính này cho biết runtime mà chương trình thực sự nhìn thấy. Thuộc tính sun.arch.data.model là thuộc tính phụ thuộc triển khai; nếu không có, hãy dùng thông tin kiến trúc do runtime hoặc hệ điều hành cung cấp.

### 2.2. Kiểm tra phiên bản và cờ khởi chạy

Các lệnh cơ bản:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

Trên HotSpot, có thể xem cờ VM:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Trong tiến trình HotSpot đang chạy:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Thay PID bằng mã tiến trình Java cần kiểm tra. Những lệnh và cờ trên gắn với HotSpot hoặc phiên bản JDK cụ thể; không giả định JVM khác sẽ hỗ trợ cùng cú pháp.

Khi xem kết quả, chú ý các cờ như UseCompressedOops, UseCompressedClassPointers và ObjectAlignmentInBytes nếu runtime có công bố chúng. Đây là thông tin giúp giải thích vì sao cùng một lớp có shallow size khác nhau giữa hai môi trường.

### 2.3. Đo trong cùng điều kiện triển khai

Để so sánh hai lần chạy, cần giữ nhất quán:

- Cùng bản JDK và cùng JVM implementation.
- Cùng kiến trúc CPU và hệ điều hành nếu có thể.
- Cùng heap settings và các cờ VM ảnh hưởng layout.
- Cùng classpath/module path và phiên bản thư viện.
- Cùng class loader định nghĩa các lớp được đo.

Nếu ứng dụng chạy trong container, hãy đo từ tiến trình trong container với đúng image và command line production. Đo trên máy phát triển có JDK hoặc cờ khác có thể cho kết quả không đại diện.

## 3. Chọn đúng loại kích thước cần đo

Trước khi mở công cụ, hãy xác định câu hỏi. “Object này tốn bao nhiêu bộ nhớ?” có thể đang nói đến nhiều đại lượng khác nhau.

| Đại lượng | Nội dung |
|---|---|
| Shallow size | Kích thước vùng nhớ của chính object, gồm header, trường instance và padding theo layout của JVM |
| Referenced object size | Kích thước của object khác được trường tham chiếu trỏ tới; object đó có vùng cấp phát riêng |
| Graph footprint | Tổng kích thước các object được duyệt từ một root theo quy tắc của công cụ; object dùng chung được tính theo cách công cụ quản lý tập đã thăm |
| Retained size | Lượng bộ nhớ có thể được giải phóng nếu một object hoặc tập object không còn giữ các object đó sống, theo phân tích dominator của heap graph |
| Allocation rate | Lượng hoặc số object được cấp phát trong một khoảng thời gian |
| Live heap | Bộ nhớ heap đang được các object còn sống sử dụng tại thời điểm quan sát |

Ví dụ, một Order có trường Customer customer. Shallow size của Order tính ô tham chiếu customer, nhưng không cộng kích thước Customer. Graph footprint bắt đầu từ Order có thể tính thêm Customer và những object mà Customer tham chiếu. Retained size lại trả lời câu hỏi về những object sẽ mất khả năng được giữ sống nếu Order không còn tồn tại.

Không cộng các đại lượng này với nhau một cách tùy tiện. Hãy ghi rõ đang báo cáo shallow size, graph footprint, retained size hay allocation.

## 4. JOL: công cụ quan sát object layout

**Java Object Layout (JOL)** là thư viện và bộ công cụ của OpenJDK dùng để phân tích layout object trên JVM đang chạy. JOL đặc biệt hữu ích khi cần biết:

- Header chiếm bao nhiêu byte theo runtime hiện tại.
- Trường nào nằm ở offset nào.
- Có khoảng trống giữa các trường hay ở cuối object hay không.
- Instance size sau căn chỉnh là bao nhiêu.
- Đồ thị object bắt đầu từ một root có footprint ra sao.

JOL đọc thông tin triển khai từ VM và có thể dùng các cơ chế nội bộ để suy ra layout. Kết quả cần được hiểu trong bối cảnh runtime cụ thể; nếu JOL cảnh báo không lấy được một số thông tin hoặc VM không được hỗ trợ đầy đủ, hãy xem đó là giới hạn đo và kiểm tra tài liệu của phiên bản JOL/JVM đang dùng.

### 4.1. Thêm JOL vào dự án

Với Maven, thêm dependency:

~~~xml
<dependency>
    <groupId>org.openjdk.jol</groupId>
    <artifactId>jol-core</artifactId>
    <version>0.17</version>
</dependency>
~~~

Nếu dùng Gradle:

~~~groovy
dependencies {
    implementation("org.openjdk.jol:jol-core:0.17")
}
~~~

Hãy chọn phiên bản JOL phù hợp với JDK của dự án và kiểm tra ghi chú phát hành nếu dùng runtime mới hoặc JVM khác HotSpot.

### 4.2. Xem thông tin VM

Ví dụ đầu tiên:

~~~java
import org.openjdk.jol.vm.VM;

public class JolVmInfo {
    public static void main(String[] args) {
        System.out.println(VM.current().details());
    }
}
~~~

Thông tin này giúp nhận diện một số đặc điểm layout mà JOL phát hiện được, ví dụ kiến trúc, căn chỉnh object, kích thước tham chiếu và các tùy chọn nén. Hãy lưu output cùng kết quả đo để lần sau có thể so sánh đúng ngữ cảnh.

### 4.3. Xem layout của một instance

Xét các lớp:

~~~java
class Customer {
    int id;
    String name;
}

class Order {
    long orderId;
    int itemCount;
    boolean paid;
    Customer customer;
}
~~~

Dùng JOL:

~~~java
import org.openjdk.jol.info.ClassLayout;

public class InspectOrder {
    public static void main(String[] args) {
        Order order = new Order();
        order.orderId = 9001L;
        order.itemCount = 3;
        order.paid = true;
        order.customer = new Customer();

        System.out.println(
                ClassLayout.parseInstance(order).toPrintable()
        );
    }
}
~~~

ClassLayout.parseInstance(order).toPrintable() có thể hiển thị:

- Địa chỉ tương đối/offset của từng vùng trong instance.
- Các thành phần header mà JOL nhận diện.
- Trường và kiểu trường.
- Khoảng trống do căn chỉnh.
- Instance size cuối cùng.

Output minh họa có thể có dạng:

~~~text
com.example.Order object internals:
 OFFSET  SIZE     TYPE DESCRIPTION
      0     ...          (object header)
     ..      8   long    Order.orderId
     ..      4   int     Order.itemCount
     ..      1   boolean Order.paid
     ..      4   Customer Order.customer
     ..     ...          (alignment/padding)
Instance size: ... bytes
~~~

Các dấu ba chấm là phần phụ thuộc runtime, không phải số byte cố định. Không dùng output minh họa này làm layout chuẩn cho mọi JVM.

### 4.4. parseInstance và parseClass

Hai cách gọi thường gặp:

- ClassLayout.parseInstance(object) phân tích một instance cụ thể trên runtime hiện tại.
- ClassLayout.parseClass(SomeType.class) phân tích layout mà JOL suy ra cho lớp, không cần một instance đã được tạo.

Khi cần đối chiếu trạng thái runtime của một object cụ thể, ưu tiên parseInstance. Với lớp có kế thừa, trường static và các lựa chọn layout phụ thuộc cấu hình, đọc kỹ output thay vì suy luận từ khai báo mã nguồn.

### 4.5. Xem đồ thị object

Shallow size không bao gồm các object được tham chiếu. Để xem footprint của một cụm object, dùng GraphLayout:

~~~java
import org.openjdk.jol.info.GraphLayout;

public class InspectOrderGraph {
    public static void main(String[] args) {
        Order order = new Order();
        order.orderId = 9001L;
        order.customer = new Customer();
        order.customer.id = 42;
        order.customer.name = "Linh";

        GraphLayout graph = GraphLayout.parseInstance(order);
        System.out.println(graph.toPrintable());
        System.out.println(graph.toFootprint());
    }
}
~~~

GraphLayout duyệt các object có thể đi tới từ root được truyền vào và tổng hợp footprint theo cách JOL nhận diện. Đây là cách hữu ích để thấy một object nhỏ có thể giữ sống nhiều object khác.

Một số điểm cần lưu ý:

- Graph footprint không phải shallow size của root.
- Một object được chia sẻ bởi nhiều đường tham chiếu trong cùng đồ thị cần được tính theo tập object đã phát hiện, không cộng lặp mỗi lần gặp tham chiếu.
- Root không tự động bao gồm mọi object trong heap hoặc mọi static field của ứng dụng.
- Đồ thị có thể thay đổi trong lúc đo nếu ứng dụng đang sửa các tham chiếu đồng thời.
- Kết quả phụ thuộc khả năng duyệt object của JOL và runtime.

### 4.6. Đo mảng

Mảng có header riêng chứa thông tin như độ dài và vùng dữ liệu phần tử. Ví dụ:

~~~java
int[] numbers = new int[100];
String[] names = new String[100];

System.out.println(ClassLayout.parseInstance(numbers).toPrintable());
System.out.println(ClassLayout.parseInstance(names).toPrintable());
~~~

Mảng int lưu trực tiếp các giá trị nguyên thủy. Mảng String lưu các tham chiếu; các đối tượng String được tham chiếu có vùng cấp phát riêng. Vì thế, shallow size của String[] không cộng kích thước của từng String.

## 5. Đọc kết quả JOL đúng cách

Khi xem output, tập trung vào các phần sau:

### 5.1. Object header

Header chứa thông tin nội bộ của VM, chẳng hạn trạng thái khóa, identity hash code, tuổi hoặc thông tin lớp tùy layout và trạng thái runtime. Cách mã hóa và kích thước header phụ thuộc JVM, phiên bản và tùy chọn.

Không mặc định header luôn là 12 hoặc 16 byte. Đây chỉ là những con số có thể gặp trong một số cấu hình HotSpot 64-bit truyền thống. Các phiên bản hoặc chế độ header mới có thể khác.

### 5.2. Offset của trường

Offset cho biết vị trí tương đối của trường trong instance. HotSpot có thể sắp xếp trường để đáp ứng yêu cầu căn chỉnh hoặc giảm khoảng trống; không nên giả định thứ tự trong heap giống hệt thứ tự khai báo trong mã nguồn.

Trường static không nằm trong từng instance và không được tính vào shallow size của instance. Một lớp con có cả trường kế thừa và trường tự khai báo; layout thực tế cần xem trên kết quả công cụ.

### 5.3. Padding

Padding có thể xuất hiện giữa các trường hoặc ở cuối object. Mục đích là đáp ứng yêu cầu căn chỉnh của VM và kiến trúc.

Một phép tính khái quát:

~~~text
rawSize = headerSize + fieldStorage + internalPadding
instanceSize = alignUp(rawSize, objectAlignment)
~~~

Đây là mô hình để hiểu kết quả, không phải thuật toán phổ quát để tự tính mọi object. JOL cho biết layout mà nó quan sát hoặc suy ra trên runtime hiện tại.

### 5.4. Tham chiếu nén

Nếu VM dùng compressed references, một trường tham chiếu có thể nhỏ hơn con trỏ máy. Vì vậy, đừng suy ra kích thước trường reference từ việc máy là 64-bit.

Hãy kiểm tra VM details và cờ runtime. Cùng một lớp có thể có instance size khác nhau khi Compressed Oops hoặc Compressed Class Pointers thay đổi.

## 6. Instrumentation: ước lượng shallow size từ Java agent

Java Instrumentation cung cấp API getObjectSize(Object). API này trả về một **ước lượng phụ thuộc triển khai** về lượng bộ nhớ được object chỉ định sử dụng. Nó hữu ích khi cần đo shallow size từ mã Java, nhưng không bao gồm toàn bộ các object được tham chiếu.

Để lấy đối tượng Instrumentation, ứng dụng thường nạp một Java agent qua tùy chọn -javaagent.

### 6.1. Agent tối thiểu

~~~java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    private SizeAgent() { }

    public static void premain(
            String agentArgs,
            Instrumentation inst
    ) {
        instrumentation = inst;
    }

    public static long shallowSizeOf(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException("Agent chưa được nạp");
        }
        return instrumentation.getObjectSize(object);
    }
}
~~~

Manifest của agent cần khai báo:

~~~text
Premain-Class: SizeAgent
~~~

Đóng gói lớp agent thành JAR có manifest trên, sau đó khởi chạy ứng dụng:

~~~bash
java -javaagent:size-agent.jar -jar application.jar
~~~

Trong ứng dụng:

~~~java
Order order = new Order();
long bytes = SizeAgent.shallowSizeOf(order);
System.out.println("shallow size estimate = " + bytes);
~~~

### 6.2. Giới hạn của getObjectSize

getObjectSize:

- Trả về ước lượng theo cách triển khai JVM, không phải cam kết về một con số portable giữa các VM.
- Đo object được truyền vào, không tự cộng object được tham chiếu.
- Không cho biết offset từng trường hoặc vị trí padding; dùng JOL nếu cần layout chi tiết.
- Không đo retained size hay toàn bộ graph footprint.

Instrumentation phù hợp cho phép đo nhanh trong ứng dụng hoặc công cụ nội bộ. Nếu cần giải thích vì sao object có kích thước đó, hãy dùng JOL để xem header, trường và căn chỉnh.

## 7. Heap dump và Eclipse Memory Analyzer

Khi câu hỏi chuyển từ “một object được bố trí thế nào?” sang “ứng dụng đang giữ bao nhiêu object và vì sao chúng chưa được giải phóng?”, heap dump phù hợp hơn.

Heap dump ghi lại các object trong heap cùng quan hệ tham chiếu mà định dạng dump hỗ trợ. Công cụ phân tích như Eclipse Memory Analyzer (MAT) có thể giúp:

- Thống kê số lượng object theo lớp.
- Xem shallow heap theo lớp hoặc instance.
- Xem dominator tree.
- Tính retained size.
- Tìm đường tham chiếu đến GC roots.
- Phát hiện collection tăng không giới hạn hoặc object bị giữ sống ngoài dự kiến.

### 7.1. Tạo heap dump trên HotSpot

Với tiến trình HotSpot, có thể dùng:

~~~bash
jcmd <pid> GC.heap_dump C:\dumps\service.hprof
~~~

Thay PID bằng process ID thực tế và chọn đường dẫn mà tiến trình có quyền ghi. Cú pháp và tùy chọn có thể khác theo JDK; kiểm tra trợ giúp của jcmd trên đúng runtime trước khi chạy.

Tạo heap dump có thể gây pause đáng kể, tạo file lớn và trong một số chế độ có thể yêu cầu GC. Hãy cân nhắc thời điểm, dung lượng đĩa và tác động đến dịch vụ trước khi thực hiện trên production.

Với OpenJ9 hoặc JVM khác, cách tạo dump và công cụ phân tích có thể khác. Hãy dùng tài liệu và tiện ích đi kèm đúng bản phân phối; không giả định lệnh HotSpot luôn có sẵn.

### 7.2. Shallow size và retained size trong MAT

Trong MAT:

- Shallow Heap là kích thước của chính object theo thông tin heap dump và cách công cụ diễn giải.
- Retained Heap là tổng kích thước của tập object mà object đang xét giữ sống theo phân tích dominator.
- Dominator Tree giúp tìm các object hoặc nhánh tham chiếu chi phối phần lớn heap.
- Paths to GC Roots giúp tìm đường từ object đến một root đang giữ nó sống.

Ví dụ, một cache có shallow size nhỏ nhưng giữ hàng trăm nghìn Customer. Retained size của cache có thể lớn vì khi cache không còn reachable, nhiều Customer cũng có thể được giải phóng.

Retained size là đại lượng phụ thuộc cấu trúc đồ thị tham chiếu và cách phân tích dominator. Nó không phải tổng kích thước mọi object mà một trường có thể trỏ tới trong mọi thời điểm.

### 7.3. Heap dump có thay thế JOL không?

Không. Heap dump phù hợp để xem trạng thái heap của cả tiến trình và điều tra object retention. JOL phù hợp hơn để xem layout chi tiết của một instance trên JVM đang chạy.

Heap dump có thể cho biết một lớp có shallow heap trung bình hoặc tổng shallow heap bao nhiêu trong snapshot, nhưng không phải lúc nào cũng giải thích được từng offset trường hoặc chi tiết header nội bộ như JOL.

## 8. Java Flight Recorder: quan sát nơi object được cấp phát

Java Flight Recorder (JFR) ghi lại các sự kiện runtime với overhead thường thấp khi dùng cấu hình phù hợp. Với bài toán object, JFR giúp tìm:

- Những lớp nào được cấp phát nhiều.
- Stack trace nào tạo ra object.
- Allocation rate thay đổi theo thời gian.
- Các đợt cấp phát lớn hoặc mẫu allocation đáng chú ý.

Các sự kiện allocation và mức chi tiết có thể thay đổi theo JDK, cấu hình recording và loại event. Một số event ghi nhận allocation mẫu (sampling), nên không đại diện chính xác cho mọi object đã được tạo.

### 8.1. Ghi recording

Trên HotSpot có JFR, có thể bắt đầu recording cho một tiến trình:

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile filename=C:\dumps\allocation.jfr duration=60s
~~~

Sau khi recording hoàn tất, dùng công cụ jfr hoặc JDK Mission Control để phân tích. Tên event, trường dữ liệu và cách cấu hình phụ thuộc JDK. Có thể lọc các event allocation mà bản recording thực sự chứa, ví dụ event mẫu cấp phát object.

### 8.2. JFR trả lời câu hỏi nào?

JFR phù hợp để trả lời:

- Lớp nào tạo nhiều object trong khoảng thời gian quan sát?
- Stack trace nào là nguồn cấp phát đáng chú ý?
- Allocation tăng ở thời điểm nào trong workload?
- Thay đổi mã có làm giảm allocation rate hay không?

JFR không thay thế JOL khi cần biết offset trường và header. Một event allocation cũng không tự cho biết object còn sống bao lâu hoặc retained size của nó trong heap.

## 9. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp | Kết quả chính |
|---|---|---|
| Một instance có header, field offset và padding ra sao? | JOL ClassLayout | Layout chi tiết và shallow instance size |
| Một object cùng các object nó tham chiếu tạo footprint bao nhiêu? | JOL GraphLayout | Graph footprint từ root được chọn |
| Muốn lấy ước lượng shallow size ngay trong mã Java? | Instrumentation.getObjectSize | Số byte ước lượng cho object được truyền vào |
| Lớp nào đang chiếm nhiều heap và object nào giữ chúng sống? | Heap dump + MAT | Histogram, shallow heap, dominator tree, retained size |
| Object được tạo ở đâu và allocation tăng khi nào? | JFR | Allocation event/sample, stack trace và xu hướng theo thời gian |
| Heap tổng thể đang dùng bao nhiêu? | JMX/Runtime memory metrics hoặc công cụ giám sát JVM | Heap used/committed/max ở mức tiến trình |

Các công cụ bổ sung cho nhau. Một quy trình điều tra có thể bắt đầu bằng JFR để tìm nguồn allocation, dùng heap dump để xác định object còn sống và bị giữ bởi ai, rồi dùng JOL để giải thích layout của lớp quan trọng.

## 10. Vì sao Runtime.totalMemory() không đo được một object?

Java cung cấp:

~~~java
Runtime runtime = Runtime.getRuntime();

long total = runtime.totalMemory();
long free = runtime.freeMemory();
long max = runtime.maxMemory();
long used = total - free;

System.out.println("heap used = " + used);
System.out.println("heap committed = " + total);
System.out.println("heap max = " + max);
~~~

Các giá trị này mô tả heap ở mức runtime:

- totalMemory là lượng heap hiện được JVM cấp/commit.
- freeMemory là phần còn trống trong lượng heap đó.
- maxMemory là giới hạn heap mà JVM có thể sử dụng theo cấu hình hiện tại.

Chúng không cho biết một instance riêng lẻ chiếm bao nhiêu byte. Chênh lệch heap trước và sau khi tạo object cũng không phải phép đo đáng tin cậy cho một instance, vì GC, cấp phát theo vùng, TLAB, JIT, object khác và hoạt động nền có thể làm số liệu thay đổi.

## 11. Ví dụ quy trình đo một lớp thực tế

Giả sử ứng dụng có lớp Order được tạo hàng triệu lần:

~~~java
class Order {
    long id;
    int itemCount;
    boolean paid;
    Customer customer;
}

class Customer {
    long id;
    String name;
    String region;
}
~~~

Có thể tiến hành như sau:

### Bước 1: Ghi nhận runtime

Thu thập java.version, java.vm.name, java.vm.vendor, java.vm.version, os.arch và các cờ VM liên quan. Lưu cả command line của tiến trình nếu cần tái hiện.

### Bước 2: Dùng JOL đo một instance đại diện

Tạo Order với các trường được gán và in:

~~~java
System.out.println(VM.current().details());
System.out.println(ClassLayout.parseInstance(order).toPrintable());
~~~

Ghi lại header, offset trường, padding và instance size. Lặp lại trong runtime đích nếu kết quả cần dùng cho production.

### Bước 3: Đo graph footprint

~~~java
System.out.println(
        GraphLayout.parseInstance(order).toFootprint()
);
~~~

Kết quả giúp biết một Order giữ sống bao nhiêu object thông qua các trường tham chiếu. So sánh với shallow size để xác định phần chi phí nằm ở object gốc hay các object con.

### Bước 4: Dùng JFR tìm nguồn tạo Order

Ghi allocation profile trong workload đại diện. Kiểm tra stack trace tạo Order và các lớp liên quan. Nếu số lượng Order tăng bất thường, xác định đường code tạo ra chúng.

### Bước 5: Dùng heap dump khi nghi ngờ retention

Chụp heap dump trong điều kiện có thể tái hiện. Dùng MAT xem histogram, dominator tree và đường đến GC roots. Nếu Order còn sống lâu hơn dự kiến, tìm collection, cache, ThreadLocal hoặc listener đang giữ tham chiếu.

### Bước 6: Thử thay đổi và đo lại

Sau khi thay đổi cấu trúc dữ liệu hoặc giảm số object, chạy cùng workload và cùng runtime settings. So sánh allocation rate, live heap, retained size và latency; không chỉ nhìn một con số shallow size.

## 12. Những sai lầm khi đo object layout

1. **“Mọi JVM 64-bit đều có reference 8 byte.”** Không đúng. Một số HotSpot 64-bit có thể dùng compressed references.
2. **“Cộng kích thước các trường là ra instance size.”** Chưa đủ. Còn header, sắp xếp trường, khoảng trống và padding.
3. **“Thứ tự khai báo là thứ tự trong heap.”** Không được bảo đảm. JVM có thể bố trí trường theo thuật toán riêng.
4. **“Shallow size bao gồm object được tham chiếu.”** Không đúng. Các object đó có vùng cấp phát riêng.
5. **“Graph footprint chính là retained size.”** Không đúng. Graph footprint duyệt các object từ root; retained size dựa trên dominator và khả năng giải phóng.
6. **“Instrumentation.getObjectSize là số byte portable.”** Không đúng. Đây là ước lượng phụ thuộc triển khai và chỉ áp dụng cho object được truyền vào.
7. **“Runtime.totalMemory() trừ freeMemory() cho biết kích thước object vừa tạo.”** Không đúng. Đây là số liệu heap tổng thể, chịu ảnh hưởng của GC và cấp phát khác.
8. **“JFR allocation sample cho biết chính xác mọi object.”** Không đúng. Event sampling là mẫu thống kê và phụ thuộc cấu hình.
9. **“Heap dump luôn không ảnh hưởng ứng dụng.”** Không đúng. Tạo dump có thể gây pause và sử dụng nhiều dung lượng đĩa.
10. **“Một kết quả JOL có thể áp dụng cho mọi JDK.”** Không đúng. Kết quả gắn với runtime, kiến trúc và cờ đã đo.

## 13. Checklist để báo cáo kết quả đo

Khi ghi lại kết quả layout, nên kèm:

- JDK version và JVM vendor/name/version.
- Kiến trúc hệ điều hành/CPU.
- Các cờ liên quan như compressed references và object alignment nếu có.
- Phiên bản JOL hoặc công cụ đo.
- Tên lớp, class loader và điều kiện tạo instance.
- Shallow size hay graph footprint; nếu là graph thì root nào được dùng.
- Có cảnh báo hoặc giới hạn nào từ công cụ hay không.
- Kết quả được lấy trong môi trường thử nghiệm hay production.

Ví dụ báo cáo ngắn:

~~~text
Runtime: HotSpot, JDK <version>, 64-bit
Layout tool: JOL <version>
Target: com.example.Order
Measurement: ClassLayout.parseInstance(order)
Result: instance size <measured bytes>
Notes: compressed-reference flags and object alignment recorded with VM details
~~~

Không điền số giả định vào báo cáo. Hãy dùng output thật của tiến trình và lưu điều kiện đo cùng kết quả.

## Kết luận

Bố trí object là chi tiết triển khai của JVM nên phải được quan sát trên đúng runtime, phiên bản, kiến trúc và cờ khởi chạy. JOL là lựa chọn phù hợp để xem header, offset trường, padding và graph footprint. Instrumentation cung cấp ước lượng shallow size trong ứng dụng. Heap dump cùng MAT giúp phân tích số lượng và retained size; JFR giúp tìm nguồn và xu hướng allocation.

Khi điều tra bộ nhớ, hãy xác định trước đại lượng cần đo, sau đó chọn công cụ tương ứng. Kết hợp layout chi tiết, đồ thị tham chiếu, retained size và allocation profile sẽ giải thích được cả chi phí của một instance lẫn lý do ứng dụng tạo hoặc giữ quá nhiều object. Mọi kết quả cần đi kèm thông tin runtime để tránh áp dụng nhầm số liệu giữa các JVM khác nhau.
