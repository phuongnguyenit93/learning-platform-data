# Bộ nạp lớp, vùng dữ liệu runtime và bộ máy thực thi

JVM (Java Virtual Machine) là môi trường thực thi định nghĩa cách một chương trình Java được nạp, biểu diễn trong bộ nhớ và chạy. Khi biên dịch mã nguồn Java, trình biên dịch thường tạo ra tệp class chứa bytecode. JVM tiếp nhận các định nghĩa lớp đó, kiểm tra và liên kết chúng, cấp phát các vùng dữ liệu cần thiết, rồi thực thi bytecode bằng trình thông dịch hoặc mã máy do JIT compiler sinh ra.

Ba bộ phận trong bài học liên kết chặt chẽ với nhau:

- **Bộ nạp lớp (Class Loading Subsystem)** tìm và đưa định nghĩa lớp vào JVM, sau đó liên kết và khởi tạo lớp.
- **Các vùng dữ liệu runtime (Runtime Data Areas)** lưu đối tượng, thông tin lớp, khung ngăn xếp của từng luồng và trạng thái thực thi.
- **Bộ máy thực thi (Execution Engine)** đọc bytecode, thực thi lệnh và biên dịch những đoạn mã chạy thường xuyên thành mã máy để tăng hiệu năng.

Đây là kiến trúc logic được mô tả bởi đặc tả JVM. Một JVM cụ thể như HotSpot có thể tổ chức các cấu trúc nội bộ và tối ưu hóa khác nhau. Vì vậy, cần phân biệt khái niệm được đặc tả bảo đảm với chi tiết riêng của một bản triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời nạp, liên kết và khởi tạo một lớp Java.
2. Giải thích vai trò của các class loader và vì sao class loader tham gia xác định danh tính của một kiểu dữ liệu.
3. Phân biệt heap, method area, runtime constant pool, Java stack, PC register và native method stack.
4. Theo dõi cách một lời gọi phương thức sử dụng frame và operand stack.
5. Giải thích cách interpreter và JIT compiler phối hợp để thực thi bytecode.
6. Liên hệ các vùng dữ liệu với GC, thread dump, heap dump và Java Flight Recorder khi phân tích lỗi runtime.

## 1. Từ mã nguồn đến định nghĩa lớp trong JVM

### 1.1. Tệp class và bytecode

Một quy trình Java điển hình có dạng:

~~~text
Mã nguồn .java
      |
      | javac
      v
Tệp .class (bytecode và metadata)
      |
      | JVM nạp và liên kết
      v
Định nghĩa lớp trong runtime
      |
      | interpreter và/hoặc JIT
      v
Lệnh máy chạy trên CPU
~~~

Tệp class không phải mã máy dành riêng cho một bộ xử lý. Nó chứa một biểu diễn trung gian có cấu trúc, bao gồm:

- **Magic number và phiên bản class file:** giúp JVM nhận diện định dạng và kiểm tra phiên bản bytecode.
- **Constant pool:** các hằng số, tên lớp, tên phương thức, kiểu dữ liệu và tham chiếu ký hiệu mà bytecode sử dụng.
- **Thông tin lớp:** tên lớp, lớp cha, interface được triển khai và các cờ truy cập.
- **Thông tin field và method:** tên, descriptor, modifier và các thuộc tính liên quan.
- **Bytecode:** chuỗi lệnh của phương thức, chẳng hạn tải biến cục bộ, cộng số nguyên, gọi phương thức hoặc trả kết quả.
- **Attributes:** metadata bổ sung như thông tin debug, annotation, exception table và thông tin generic ở dạng chữ ký.

Có thể dùng công cụ JDK để quan sát bytecode:

~~~bash
javac Demo.java
javap -c -p Demo
~~~

Tùy chọn **-c** hiển thị bytecode của các phương thức; **-p** hiển thị cả thành viên không public. Đây là cách hữu ích để nối mã Java mà ta đọc với các lệnh mà JVM thực sự nhận được.

### 1.2. Bộ nạp lớp làm gì?

Class loader chịu trách nhiệm tìm byte của một lớp và yêu cầu JVM tạo định nghĩa lớp từ byte đó. Nguồn byte có thể là thư mục class, JAR, module, mạng hoặc một nguồn tùy biến. Class loader không đơn thuần là thao tác đọc file: nó là một phần của cơ chế phân vùng namespace và kiểm soát khả năng nhìn thấy kiểu dữ liệu trong runtime.

Trong môi trường Java hiện đại thường có các loader nền tảng:

| Loader | Vai trò khái quát |
|---|---|
| Bootstrap ClassLoader | Nạp các lớp nền tảng cốt lõi của JVM. Đây là loader đặc biệt, thường được biểu diễn bằng **null** khi gọi **Class.getClassLoader()** cho lớp do nó định nghĩa. |
| Platform ClassLoader | Nạp các lớp nền tảng thuộc Java platform, nằm ngoài nhóm lớp cốt lõi do bootstrap loader nạp. |
| Application ClassLoader | Nạp lớp ứng dụng từ classpath hoặc module path của ứng dụng theo cấu hình chạy. |
| Custom ClassLoader | Cho phép ứng dụng hoặc framework nạp lớp từ nguồn và quy tắc riêng. |

Cách tổ chức loader có thể khác giữa phiên bản Java và môi trường chạy. Mô hình trên mô tả các loader thường gặp từ Java 9 trở đi; không nên mặc định mọi JVM hoặc mọi ứng dụng chỉ có đúng ba loader.

### 1.3. Parent delegation và danh tính lớp

Với cơ chế parent-first phổ biến, một loader thường hỏi loader cha trước khi tự tìm lớp. Cách này giúp các lớp nền tảng được dùng nhất quán và hạn chế việc ứng dụng vô tình thay thế lớp hệ thống. Nếu loader cha không tìm được lớp, loader hiện tại mới thử tìm theo nguồn của nó.

Một số máy chủ ứng dụng, plugin framework hoặc môi trường cô lập có thể áp dụng quy tắc child-first cho một số nhóm lớp. Đây là lựa chọn kiến trúc có chủ đích và cần quản lý cẩn thận vì nó có thể tạo ra nhiều định nghĩa của cùng một tên lớp.

**Danh tính runtime của một lớp được xác định bởi tên nhị phân của lớp và defining class loader.** Vì vậy, hai lớp cùng có tên **com.example.Plugin** nhưng được định nghĩa bởi hai loader khác nhau là hai kiểu dữ liệu khác nhau trong JVM. Chúng không thể thay thế nhau chỉ vì tên và cấu trúc trông giống nhau.

Điều này giải thích một số lỗi khó hiểu trong hệ thống plugin hoặc application server:

- Ép kiểu giữa hai phiên bản lớp có cùng tên nhưng đến từ hai loader khác nhau có thể gây **ClassCastException**.
- Một interface được nạp bởi loader này và implementation được nạp trong namespace không tương thích có thể không được xem là cùng kiểu.
- Giữ tham chiếu tới class loader hoặc lớp do loader đó định nghĩa có thể khiến cả nhóm lớp không được thu hồi, kể cả khi ứng dụng không còn dùng chúng.

### 1.4. Ba giai đoạn: loading, linking và initialization

Vòng đời nạp lớp thường được mô tả qua ba giai đoạn. Linking bao gồm verification, preparation và resolution.

~~~mermaid
flowchart TD
    A["Yêu cầu sử dụng một lớp"] --> B["Loading"]
    B --> C["Verification"]
    C --> D["Preparation"]
    D --> E["Resolution"]
    E --> F["Initialization"]
    F --> G["Lớp sẵn sàng được sử dụng"]
    C -->|Không hợp lệ| X["Lỗi liên kết"]
    F -->|Khởi tạo thất bại| Y["Lỗi khởi tạo"]
~~~

**Loading – nạp lớp**

JVM tìm biểu diễn nhị phân của lớp, đọc dữ liệu class file và tạo đối tượng **Class** đại diện cho định nghĩa lớp trong runtime. Ở giai đoạn này, JVM cũng xác định loader đã định nghĩa lớp.

Nạp lớp có thể xảy ra khi chương trình bắt đầu hoặc muộn hơn, ngay khi ứng dụng lần đầu cần một lớp. Cơ chế nạp muộn giúp ứng dụng không phải nạp mọi lớp có thể dùng ngay từ đầu.

**Verification – kiểm tra tính hợp lệ**

JVM kiểm tra cấu trúc class file và bytecode để bảo đảm chúng tuân thủ các ràng buộc của định dạng và mô hình kiểu. Ví dụ, verifier kiểm tra tính hợp lệ của thao tác trên operand stack, kiểu dữ liệu tại các nhánh điều khiển và việc sử dụng biến cục bộ.

Verification là một lớp bảo vệ quan trọng trước khi bytecode được thực thi. Nó không thay thế kiểm tra đầu vào, phân quyền hay các biện pháp bảo mật ở cấp ứng dụng.

**Preparation – chuẩn bị**

JVM tạo các cấu trúc cần thiết cho lớp và chuẩn bị vùng lưu trữ cho các field tĩnh. Giá trị mặc định của kiểu dữ liệu được thiết lập ở bước này: số nguyên là **0**, boolean là **false**, tham chiếu là **null**, v.v. Các hằng tĩnh có thuộc tính **ConstantValue** có thể được thiết lập theo quy tắc của đặc tả trong quá trình chuẩn bị.

**Resolution – phân giải**

Các tham chiếu ký hiệu trong runtime constant pool được chuyển thành tham chiếu mà JVM có thể sử dụng trực tiếp. Chẳng hạn, một tham chiếu tới phương thức có tên và descriptor cần được xác định thành phương thức phù hợp trong hệ thống lớp.

JVM có thể phân giải tham chiếu sớm hoặc trì hoãn đến khi tham chiếu đó thực sự được dùng, miễn là vẫn tuân thủ hành vi được đặc tả.

**Initialization – khởi tạo**

JVM thực thi phương thức khởi tạo lớp có tên đặc biệt là **&lt;clinit&gt;**, nếu lớp có phương thức này. Trình biên dịch tạo **&lt;clinit&gt;** từ các biểu thức khởi tạo field tĩnh và các khối **static**, theo thứ tự xuất hiện trong mã nguồn.

Ví dụ:

~~~java
class Settings {
    static int limit = readLimit();

    static {
        System.out.println("Settings initialized");
    }

    static int readLimit() {
        return 100;
    }
}
~~~

Khi **Settings** được khởi tạo, JVM thực hiện phần khởi tạo field tĩnh và khối **static** theo thứ tự. Việc khởi tạo lớp được đồng bộ để chỉ hoàn tất một lần đối với một định nghĩa lớp trong runtime. Lớp cha được khởi tạo trước lớp con.

Một số hành động chủ động có thể kích hoạt khởi tạo, chẳng hạn tạo instance mới, gọi phương thức static hoặc truy cập field static không phải hằng compile-time. **Class.forName(name)** mặc định cũng yêu cầu khởi tạo lớp; overload có tham số boolean cho phép điều khiển hành vi này. Việc chỉ tham chiếu đến một hằng compile-time có thể không kích hoạt khởi tạo lớp khai báo hằng đó.

Nếu khởi tạo thất bại, lần sử dụng đầu tiên thường nhận **ExceptionInInitializerError** khi nguyên nhân là exception trong quá trình khởi tạo. Những lần sử dụng tiếp theo có thể gặp **NoClassDefFoundError** vì JVM không thể hoàn tất khởi tạo định nghĩa lớp đó.

## 2. Các vùng dữ liệu runtime của JVM

JVM chia dữ liệu cần cho thực thi thành các vùng có vòng đời và phạm vi chia sẻ khác nhau. Đặc tả phân biệt vùng dùng chung giữa các thread và vùng riêng cho từng thread.

~~~mermaid
flowchart TB
    subgraph JVM["Một tiến trình JVM"]
        subgraph Shared["Vùng dùng chung"]
            H["Heap<br/>Đối tượng và mảng"]
            M["Method Area<br/>Metadata lớp và runtime constant pool"]
        end
        subgraph T1["Thread A"]
            P1["PC Register"]
            S1["JVM Stack<br/>Frame của các lời gọi"]
            N1["Native Method Stack"]
        end
        subgraph T2["Thread B"]
            P2["PC Register"]
            S2["JVM Stack<br/>Frame của các lời gọi"]
            N2["Native Method Stack"]
        end
        E["Execution Engine"]
        G["Garbage Collector"]
        E <--> H
        E <--> M
        E <--> S1
        E <--> S2
        G <--> H
    end
~~~

### 2.1. Bảng tổng quan

| Vùng dữ liệu | Phạm vi | Nội dung và vai trò |
|---|---|---|
| Heap | Dùng chung | Đối tượng và mảng được cấp phát trong runtime; là vùng chính mà garbage collector quản lý. |
| Method Area | Dùng chung về mặt logic | Cấu trúc theo lớp, metadata field/method, mã phương thức và runtime constant pool. |
| Java Virtual Machine Stack | Riêng từng thread | Các frame tương ứng với lời gọi phương thức Java. |
| PC Register | Riêng từng thread | Theo dõi vị trí lệnh bytecode đang thực thi của thread. |
| Native Method Stack | Theo thread | Hỗ trợ thực thi phương thức native; cách triển khai cụ thể phụ thuộc JVM. |

Không phải mọi vùng đều là một khối bộ nhớ vật lý riêng biệt. Đây là mô hình logic để hiểu trách nhiệm của JVM.

### 2.2. Heap – nơi lưu đối tượng và mảng

Heap là vùng dữ liệu runtime được chia sẻ giữa các thread. Khi chương trình tạo đối tượng hoặc mảng, bộ nhớ cho chúng thường được cấp phát trên heap. Nhiều thread có thể cùng giữ tham chiếu tới một đối tượng, vì vậy truy cập đồng thời cần tuân theo các quy tắc đồng bộ và Java Memory Model.

Ví dụ:

~~~java
User user = new User("An");
int[] scores = new int[3];
~~~

Biến **user** và **scores** là các biến tham chiếu. Đối tượng **User** và mảng **int[]** là dữ liệu được tạo trong heap theo mô hình thông thường của JVM. Vị trí lưu biến tham chiếu phụ thuộc nơi biến được khai báo và cách mã được thực thi: biến cục bộ có thể nằm trong frame, còn field tham chiếu là một phần của đối tượng chứa field đó.

Heap được garbage collector quản lý. GC xác định các đối tượng còn có thể truy cập từ những GC root như tham chiếu trong stack của thread, tham chiếu tĩnh và một số handle native. Đối tượng không còn đường truy cập hợp lệ từ root có thể trở thành ứng viên thu hồi.

Các JVM có thể chia heap thành nhiều vùng hoặc thế hệ để tối ưu thu gom. Cách chia cụ thể phụ thuộc collector và cấu hình. Không nên suy ra rằng mọi JVM đều dùng cùng một bố cục heap.

### 2.3. Method Area và Metaspace

Method Area là vùng được đặc tả JVM mô tả để lưu cấu trúc theo lớp, chẳng hạn metadata về field, method, mã bytecode và runtime constant pool. Đặc tả không bắt buộc mọi JVM phải triển khai vùng logic này bằng cùng một cấu trúc vật lý.

Trong HotSpot hiện đại, phần lớn metadata của lớp được lưu trong **Metaspace**, một vùng native memory. Vì vậy:

- Metaspace không phải là một phần của Java heap.
- Giới hạn heap như **-Xmx** không trực tiếp đặt giới hạn cho Metaspace.
- Nạp quá nhiều lớp hoặc giữ class loader quá lâu có thể làm tăng mức sử dụng Metaspace.
- Khi một class loader đủ điều kiện được thu hồi và các lớp do nó định nghĩa không còn được sử dụng, metadata của các lớp đó có thể được giải phóng.

Đối tượng **java.lang.Class** đại diện cho lớp là một đối tượng Java và nằm trên heap trong HotSpot. Một số chi tiết gắn với lớp có thể nằm ở các vùng khác nhau. Do đó, không nên đồng nhất toàn bộ khái niệm Method Area với một địa chỉ Metaspace cụ thể.

### 2.4. Runtime Constant Pool

Mỗi class file có constant pool. Khi lớp được nạp, thông tin này được biểu diễn trong runtime constant pool gắn với định nghĩa lớp. Nó chứa literal và tham chiếu ký hiệu mà JVM cần trong quá trình liên kết và thực thi.

Ví dụ, một lệnh gọi phương thức trong bytecode có thể tham chiếu đến mục constant pool mô tả:

- Lớp hoặc interface khai báo phương thức.
- Tên phương thức.
- Descriptor mô tả kiểu tham số và kiểu trả về.

Khi cần, JVM phân giải tham chiếu ký hiệu đó thành đích có thể sử dụng trong runtime. Runtime constant pool cũng là cơ sở để hiểu vì sao lỗi thiếu lớp hoặc thiếu phương thức có thể chỉ xuất hiện khi một nhánh mã được thực thi.

### 2.5. JVM Stack và Stack Frame

Mỗi thread Java có JVM stack riêng. Mỗi lần gọi một phương thức Java, JVM tạo một **stack frame** cho lần gọi đó. Khi phương thức kết thúc bình thường hoặc ném exception ra ngoài, frame tương ứng được loại khỏi stack.

Một frame thường gồm ba nhóm dữ liệu:

1. **Local Variables:** vùng chứa tham số và biến cục bộ. Với phương thức instance, slot đầu tiên thường giữ **this**; các tham số tiếp theo chiếm những slot phù hợp với kiểu dữ liệu.
2. **Operand Stack:** ngăn xếp trung gian mà bytecode dùng để nhận toán hạng và lưu kết quả của các phép tính.
3. **Frame Data:** thông tin hỗ trợ liên kết động, xử lý trả về và các hoạt động runtime khác.

Ví dụ với phương thức:

~~~java
static int add(int a, int b) {
    int result = a + b;
    return result;
}
~~~

Một cách hình dung đơn giản về các bước thực thi là:

~~~text
Local Variables              Operand Stack
+------------------+         +------------------+
| slot 0: a        |         |                  |
| slot 1: b        |         |                  |
| slot 2: result   |         |                  |
+------------------+         +------------------+

1. iload_0       -> đẩy a lên operand stack
2. iload_1       -> đẩy b lên operand stack
3. iadd          -> lấy hai số, cộng và đẩy kết quả
4. istore_2      -> lấy kết quả, lưu vào slot 2
5. iload_2       -> đẩy result lên operand stack
6. ireturn       -> trả số nguyên về caller
~~~

Đây là mô tả khái niệm về bytecode và frame; compiler có thể sinh chuỗi lệnh ngắn hơn nếu không cần biến trung gian. Operand stack có độ sâu tối đa được mô tả trong class file, và verifier kiểm tra các thao tác stack phù hợp với kiểu dữ liệu.

Lời gọi lồng nhau tạo ra nhiều frame. Một chuỗi đệ quy quá sâu có thể làm stack vượt giới hạn và gây **StackOverflowError**. Nếu JVM không thể cấp phát thêm bộ nhớ cho stack hoặc thread, một số tình huống có thể dẫn tới **OutOfMemoryError**.

### 2.6. PC Register

Mỗi thread có PC register riêng. Với một phương thức Java thông thường, PC biểu diễn vị trí lệnh bytecode hiện tại hoặc lệnh tiếp theo cần thực thi theo mô hình JVM. Nó giúp JVM biết thread đang ở đâu khi chuyển đổi giữa các lệnh.

Khi thread đang thực thi một phương thức native, giá trị PC theo mô hình JVM không được xác định. PC register là vùng nhỏ nhưng cần thiết để mỗi thread duy trì trạng thái thực thi độc lập.

### 2.7. Native Method Stack

Một số phương thức được cài đặt bằng mã native, thường thông qua JNI hoặc cơ chế tích hợp của JVM. Native method stack hỗ trợ việc thực thi các phương thức đó. Một số JVM có thể kết hợp stack native với stack của thread hệ điều hành thay vì triển khai thành vùng tách biệt.

Khi điều tra lỗi, cần nhớ rằng tiến trình Java dùng cả bộ nhớ native. Native stack, Metaspace, code cache và direct buffer có thể tiêu thụ bộ nhớ ngoài heap. Vì thế, heap còn dung lượng không bảo đảm tiến trình luôn tạo được thread hoặc cấp phát được mọi loại bộ nhớ.

### 2.8. Những vùng thường bị nhầm với runtime data areas

**Direct memory** được dùng, chẳng hạn, bởi **ByteBuffer.allocateDirect()**. Đây là bộ nhớ native ngoài Java heap; nó không phải một vùng runtime data area riêng được liệt kê trong mô hình chuẩn ở trên.

**Code cache** là vùng bộ nhớ mà HotSpot dùng để lưu mã máy được JIT compiler sinh ra. Đây là chi tiết triển khai của HotSpot, không phải một vùng dữ liệu logic độc lập trong danh sách runtime data areas của đặc tả JVM.

**String pool** lưu các chuỗi được intern để có thể dùng chung đối tượng chuỗi tương ứng. Trong các bản HotSpot hiện đại, đối tượng String được intern nằm trên heap. Không nên mặc định String pool nằm trong PermGen hoặc Metaspace.

## 3. Bộ máy thực thi bytecode

### 3.1. Bytecode là máy stack-based

Bytecode JVM chủ yếu dùng mô hình stack-based. Lệnh thường lấy dữ liệu từ operand stack, thực hiện phép toán rồi đẩy kết quả trở lại stack. Một số lệnh đọc hoặc ghi local variable trong frame.

Ví dụ:

~~~java
public class Demo {
    public static int add(int a, int b) {
        return a + b;
    }
}
~~~

Với một compiler Java thông dụng, bytecode của **add** có thể tương đương:

~~~text
0: iload_0
1: iload_1
2: iadd
3: ireturn
~~~

- **iload_0** đẩy biến cục bộ slot 0 lên operand stack.
- **iload_1** đẩy biến cục bộ slot 1 lên operand stack.
- **iadd** lấy hai số nguyên, cộng chúng và đẩy kết quả lên stack.
- **ireturn** trả kết quả kiểu int cho phương thức gọi.

Các lệnh khác có thể tạo đối tượng (**new**), truy cập field (**getfield**, **putfield**), gọi phương thức (**invokevirtual**, **invokestatic**, **invokeinterface**, **invokespecial**) hoặc điều khiển luồng bằng các lệnh nhánh có tiền tố **if**, **goto**, **tableswitch** và **lookupswitch**.

### 3.2. Interpreter – thực thi từng lệnh

Interpreter đọc bytecode và thực hiện hành vi tương ứng của từng lệnh. Cách này cho phép JVM bắt đầu chạy mã nhanh mà không cần biên dịch toàn bộ chương trình thành mã máy trước.

Interpreter phù hợp với mã ít được gọi hoặc giai đoạn đầu của ứng dụng. Tuy nhiên, nếu một phương thức được thực thi lặp lại nhiều lần, việc diễn giải từng lệnh có thể tốn CPU hơn so với chạy mã máy đã tối ưu.

### 3.3. JIT compiler – biên dịch mã nóng

JIT (Just-In-Time) compiler biên dịch bytecode thành mã máy trong lúc chương trình đang chạy. JVM có thể thu thập thông tin runtime như tần suất gọi phương thức, nhánh thường được chọn, kiểu đối tượng xuất hiện và hành vi vòng lặp. Những thông tin đó giúp compiler chọn cách tối ưu phù hợp với hành vi thực tế.

Trong HotSpot, chế độ tiered compilation thường kết hợp các mức biên dịch. C1 có thể tạo mã máy tương đối nhanh và thu thập thêm profiling; C2 tập trung vào tối ưu sâu hơn cho các đoạn mã nóng. Cấu hình, mức biên dịch và ngưỡng kích hoạt phụ thuộc phiên bản JVM cùng các cờ runtime.

Các tối ưu thường gặp:

- **Method inlining:** chèn phần thân của một phương thức nhỏ vào nơi gọi để giảm chi phí gọi và mở thêm cơ hội tối ưu.
- **Constant folding:** tính trước biểu thức có giá trị không đổi.
- **Dead code elimination:** loại bỏ phép tính hoặc nhánh không ảnh hưởng kết quả.
- **Loop optimization:** tối ưu vòng lặp dựa trên cấu trúc và thông tin profiling.
- **Escape analysis:** phân tích đối tượng có thoát khỏi phạm vi sử dụng hay không; compiler có thể loại bỏ cấp phát hoặc thay đối tượng bằng các giá trị scalar khi điều kiện cho phép.
- **Lock elimination:** loại bỏ một số thao tác khóa khi compiler chứng minh chúng không cần thiết.
- **On-Stack Replacement (OSR):** chuyển một vòng lặp đang chạy từ chế độ thông dịch sang mã máy đã biên dịch mà không cần chờ phương thức được gọi lại từ đầu.

Không nên giả định mọi phương thức đều được JIT biên dịch hoặc mọi tối ưu luôn xảy ra. Compiler dựa trên dữ liệu runtime và các điều kiện cụ thể. Một tối ưu dựa trên giả định có thể bị hủy nếu giả định không còn đúng; JVM thực hiện **deoptimization** để quay về trạng thái thực thi an toàn hơn.

### 3.4. Vòng đời thực thi và phối hợp giữa các thành phần

Một luồng thực thi có thể đi qua chu trình khái quát sau:

~~~mermaid
flowchart TD
    A["Thread gọi phương thức"] --> B["JVM tìm định nghĩa lớp và phương thức"]
    B --> C["Tạo frame trên JVM stack"]
    C --> D["Interpreter thực thi bytecode"]
    D --> E{"Mã đủ nóng?"}
    E -->|Chưa| D
    E -->|Rồi| F["JIT biên dịch mã máy"]
    F --> G["Thực thi mã đã biên dịch"]
    G --> H{"Giả định tối ưu còn đúng?"}
    H -->|Có| G
    H -->|Không| I["Deoptimization"]
    I --> D
    G --> J["Phương thức trả về"]
    D --> J
    J --> K["Loại frame khỏi stack"]
~~~

Sơ đồ mô tả ý tưởng chung. Chiến lược chuyển đổi thực tế giữa interpreter, các mức JIT và deoptimization phụ thuộc triển khai JVM.

JIT compiler không thay đổi ngữ nghĩa chương trình Java. Mã máy được tạo ra phải giữ hành vi quan sát được theo đặc tả ngôn ngữ và JVM. Khi một phương thức trả về, kết quả được chuyển về frame của caller; khi exception lan truyền, JVM tìm exception handler phù hợp và tháo các frame không còn cần thiết.

### 3.5. Gọi phương thức native

Khi bytecode gọi một phương thức native, JVM chuyển sang phần cài đặt native tương ứng. JNI cho phép mã Java tương tác với thư viện native, nhưng ranh giới này có chi phí và yêu cầu quản lý tài nguyên cẩn thận.

Mã native có thể cấp phát bộ nhớ ngoài heap, giữ global reference hoặc tạo thread ở cấp hệ điều hành. Lỗi trong phần native có thể biểu hiện thành crash tiến trình, rò rỉ bộ nhớ native hoặc hành vi khó quan sát chỉ từ heap dump Java.

## 4. Mối liên hệ với GC, thread và quản lý tài nguyên

Các thành phần trong bài học không hoạt động độc lập.

### 4.1. GC nhìn thấy đối tượng từ đâu?

GC cần xác định đối tượng nào còn có thể truy cập. Các GC root thường bao gồm:

- Tham chiếu trong local variable và operand stack của những thread đang hoạt động.
- Tham chiếu tĩnh được giữ bởi các lớp đang sống.
- JNI global reference và một số cấu trúc nội bộ của JVM.
- Các tham chiếu nội bộ khác do JVM quản lý.

JVM có thể tạm dừng một số thread tại safepoint để thu thập trạng thái nhất quán, tùy thao tác và collector. Một số collector có các pha đồng thời với ứng dụng; vì vậy không chính xác khi nói mọi hoạt động GC đều dừng toàn bộ ứng dụng trong toàn bộ thời gian thu gom.

Một đối tượng còn được tham chiếu từ stack hoặc từ một đối tượng khác có thể tiếp tục sống. Ngược lại, một đối tượng không còn đường truy cập từ GC root có thể được thu hồi dù chương trình không chủ động gọi hàm giải phóng bộ nhớ.

### 4.2. Thread có vùng dữ liệu riêng và vùng dùng chung

Mỗi thread có PC register và JVM stack riêng, nên các lời gọi phương thức và biến cục bộ của từng thread có trạng thái thực thi độc lập. Các thread vẫn có thể truy cập cùng đối tượng trên heap hoặc cùng dữ liệu tĩnh của lớp.

Điều đó tạo ra hai nhóm vấn đề khác nhau:

- **Lỗi theo thread:** stack overflow, chuỗi gọi đệ quy quá sâu, deadlock, thread bị block, hoặc quá nhiều thread khiến hệ điều hành không thể tạo thêm thread.
- **Lỗi chia sẻ dữ liệu:** race condition, visibility và thứ tự truy cập không như mong đợi nếu thiếu đồng bộ phù hợp.

JVM stack riêng không tự động làm cho mọi dữ liệu được dùng bởi một phương thức trở thành thread-safe. Nếu nhiều thread cùng giữ tham chiếu đến một đối tượng heap, cần áp dụng quy tắc đồng bộ, immutable data hoặc các cấu trúc đồng thời phù hợp.

### 4.3. Bộ nhớ Java và bộ nhớ native

Khi phân tích bộ nhớ của tiến trình, cần nhìn rộng hơn heap:

| Nguồn sử dụng bộ nhớ | Dấu hiệu hoặc ví dụ |
|---|---|
| Java heap | Đối tượng sống lâu, cấu trúc collection tăng không giới hạn, giữ tham chiếu ngoài ý muốn. |
| Metaspace | Nạp nhiều lớp, tạo nhiều class loader hoặc không giải phóng được loader. |
| Thread stack | Tạo quá nhiều thread hoặc cấu hình stack mỗi thread quá lớn. |
| Direct memory | Dùng nhiều direct **ByteBuffer** hoặc thư viện native quản lý buffer. |
| Code cache | Lưu mã máy JIT; giới hạn hoặc trạng thái code cache có thể ảnh hưởng hoạt động biên dịch. |
| Native library | Thư viện native cấp phát bộ nhớ hoặc giữ tài nguyên ngoài cơ chế heap Java. |

Vì thế, khi thấy tiến trình Java dùng nhiều RAM nhưng heap dump không giải thích được toàn bộ mức sử dụng, cần kiểm tra cả native memory, số lượng thread, direct buffer và metadata lớp.

## 5. Theo dõi một chương trình từ class file đến runtime

Xét chương trình sau:

~~~java
public class RuntimeFlow {
    static int base = initialize();

    static {
        System.out.println("RuntimeFlow initialized");
    }

    private static int initialize() {
        return 10;
    }

    public static int add(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        int result = add(2, 3);
        System.out.println(result + base);
    }
}
~~~

Có thể biên dịch và chạy:

~~~bash
javac RuntimeFlow.java
java RuntimeFlow
~~~

Khi chạy, JVM cần nạp định nghĩa **RuntimeFlow** và các lớp mà chương trình sử dụng. JVM xác minh, chuẩn bị và phân giải các tham chiếu cần thiết. Khi phương thức main được gọi, thread chính có frame tương ứng trên JVM stack.

Việc truy cập phương thức static và field static của **RuntimeFlow** kích hoạt quá trình khởi tạo lớp nếu lớp chưa được khởi tạo. JVM thực hiện phần khởi tạo field **base**, sau đó khối **static** theo thứ tự trong mã nguồn. Phương thức **add** được gọi sẽ tạo một frame mới; các tham số nằm trong local variables và phép cộng dùng operand stack.

Khi **add** trả về, frame của nó được tháo khỏi stack và kết quả được dùng trong frame của **main**. Nếu phương thức được gọi đủ thường xuyên trong một ứng dụng chạy lâu, JVM có thể biên dịch nó bằng JIT. Trong ví dụ nhỏ này, chương trình kết thúc quá nhanh nên không nên kỳ vọng quan sát được quá trình tối ưu JIT rõ rệt.

Để xem bytecode và log nạp/khởi tạo lớp:

~~~bash
javap -c -p RuntimeFlow
java -Xlog:class+load=info,class+init=info RuntimeFlow
~~~

Cú pháp unified logging **-Xlog** có trên các JDK hiện đại. Tên tag và mức log có thể thay đổi theo phiên bản; nếu dùng JDK cũ, cần tham khảo tùy chọn logging tương ứng của bản đó.

## 6. Dùng công cụ runtime để điều tra vấn đề

Hiểu kiến trúc giúp chọn đúng dữ liệu cần quan sát. Một số công cụ thường dùng trong JDK:

| Công cụ | Mục đích |
|---|---|
| **javap -c -v ClassName** | Xem bytecode, constant pool và metadata class file. |
| **jcmd &lt;pid&gt; VM.classloaders** | Xem cây hoặc thông tin class loader mà JVM cung cấp. |
| **jcmd &lt;pid&gt; GC.heap_info** | Xem thông tin tổng quan heap. |
| **jcmd &lt;pid&gt; Thread.print** | Lấy thread dump để kiểm tra trạng thái thread và stack trace. |
| **jcmd &lt;pid&gt; Compiler.codecache** | Kiểm tra thông tin code cache trên JVM hỗ trợ lệnh này. |
| **jcmd &lt;pid&gt; JFR.start ...** | Bắt đầu ghi Java Flight Recorder với cấu hình phù hợp. |

Các diagnostic command khả dụng tùy phiên bản JDK và bản JVM. Chạy **jcmd &lt;pid&gt; help** để xem danh sách lệnh được tiến trình hỗ trợ. Các lệnh cần PID của tiến trình Java đang chạy; không dùng chuỗi **&lt;pid&gt;** nguyên văn.

### 6.1. Đọc triệu chứng theo vùng dữ liệu

| Triệu chứng | Khu vực cần xem | Hướng điều tra |
|---|---|---|
| **ClassNotFoundException** | Class loader và nguồn class | Kiểm tra classpath/module path, tên lớp, loader đang thực hiện yêu cầu và nguồn byte. |
| **NoClassDefFoundError** | Linking hoặc initialization | Kiểm tra dependency lúc runtime; xem lớp có từng thất bại khi khởi tạo hay không. |
| **ClassCastException** với lớp có tên giống nhau | Danh tính class loader | So sánh defining loader của hai đối tượng và cách framework nạp lớp. |
| **VerifyError** | Class file và bytecode | Kiểm tra bytecode, phiên bản công cụ biên dịch, bytecode enhancement hoặc instrumentation. |
| **StackOverflowError** | JVM stack | Kiểm tra đệ quy, chuỗi gọi lặp và kích thước stack. |
| **OutOfMemoryError: Java heap space** | Heap | Dùng heap dump, histogram và GC log để tìm đối tượng sống lâu hoặc tốc độ cấp phát quá cao. |
| **OutOfMemoryError: Metaspace** | Metadata lớp | Kiểm tra số lượng lớp, vòng đời class loader và cấu hình giới hạn Metaspace. |
| Không tạo được thread hoặc **unable to create native thread** | Native memory và thread | Kiểm tra số lượng thread, stack mỗi thread và giới hạn tài nguyên của hệ điều hành. |
| CPU cao trong phương thức Java | Execution Engine | Dùng JFR hoặc profiler để tìm phương thức nóng, vòng lặp tốn CPU và chi phí đồng bộ. |

### 6.2. GC log, heap dump, thread dump và JFR trả lời các câu hỏi khác nhau

- **GC log** cho biết thời điểm và nguyên nhân GC, dung lượng heap trước/sau thu gom, thời gian pause và hành vi của collector. Nó hữu ích khi điều tra độ trễ hoặc áp lực cấp phát.
- **Heap dump** là ảnh chụp các đối tượng và quan hệ tham chiếu trong heap tại một thời điểm. Nó giúp tìm retained object, đường tham chiếu giữ đối tượng và dấu hiệu rò rỉ bộ nhớ Java.
- **Thread dump** cho biết thread đang chạy, chờ monitor, chờ điều kiện hay bị block, kèm stack trace. Nó phù hợp để điều tra deadlock, nghẽn luồng và các lời gọi đang mắc kẹt.
- **Java Flight Recorder (JFR)** ghi nhận sự kiện runtime theo thời gian như CPU, allocation, GC, thread, lock contention, class loading và compilation. JFR giúp liên kết các triệu chứng thay vì chỉ nhìn một ảnh chụp đơn lẻ.

Không công cụ nào tự giải thích toàn bộ nguyên nhân. Ví dụ, heap dump có thể cho thấy đối tượng đang được giữ nhưng không nhất thiết cho biết vì sao nghiệp vụ tiếp tục giữ tham chiếu; cần lần theo đường tham chiếu và đối chiếu với luồng xử lý của ứng dụng.

## 7. Những nhầm lẫn cần tránh

1. **Cho rằng bytecode đã là mã máy.** Bytecode là định dạng lệnh trung gian của JVM. Interpreter có thể thực thi bytecode; JIT có thể biên dịch bytecode thành mã máy khi chương trình chạy.
2. **Cho rằng class loader chỉ đọc file.** Class loader còn xác định namespace và tham gia vào danh tính kiểu dữ liệu.
3. **Cho rằng hai lớp cùng tên luôn là cùng một kiểu.** Cần xét cả defining class loader.
4. **Đồng nhất Method Area với Metaspace.** Method Area là khái niệm logic của đặc tả; Metaspace là cách HotSpot lưu phần lớn metadata lớp trong native memory.
5. **Cho rằng mọi biến đều nằm trên stack và mọi đối tượng đều nằm ở một vị trí cố định.** Vị trí dữ liệu phụ thuộc loại biến, cấu trúc đối tượng và tối ưu hóa của JVM.
6. **Cho rằng toàn bộ bộ nhớ tiến trình nằm trong heap.** Stack, Metaspace, code cache, direct memory và thư viện native đều có thể dùng bộ nhớ ngoài heap.
7. **Cho rằng mọi phương thức đều được JIT biên dịch.** JVM có thể tiếp tục diễn giải mã ít nóng; quyết định biên dịch phụ thuộc profiling và triển khai.
8. **Cho rằng GC thu hồi mọi đối tượng mà ứng dụng không còn chủ động dùng.** GC dựa trên khả năng truy cập từ GC root. Một tham chiếu còn tồn tại trong collection, static field hoặc thread có thể giữ đối tượng sống ngoài dự kiến.

## Kết luận

Khi một chương trình Java chạy, class loader đưa định nghĩa lớp vào JVM và hoàn tất các bước liên kết, khởi tạo. Các vùng dữ liệu runtime giữ trạng thái lớp, đối tượng và trạng thái riêng của từng thread. Execution Engine thực thi bytecode, đồng thời có thể dùng JIT để tạo mã máy cho các đoạn mã nóng.

Ba phần này tạo thành nền tảng để hiểu hành vi runtime: lỗi nạp lớp thường hướng đến class loader và linking; lỗi bộ nhớ cần xác định heap hay native memory; lỗi luồng cần xem stack và trạng thái thread; còn vấn đề CPU thường cần quan sát mã nóng và hoạt động biên dịch. Khi đọc GC log, thread dump, heap dump hoặc JFR, hãy luôn gắn dữ liệu quan sát được với đúng thành phần kiến trúc đang chịu trách nhiệm.
