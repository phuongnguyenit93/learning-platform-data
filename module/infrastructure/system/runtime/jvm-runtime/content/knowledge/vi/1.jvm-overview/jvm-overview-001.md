# JVM là gì và vai trò trong quá trình chạy chương trình Java

## 1. JVM là gì?

**JVM (Java Virtual Machine – máy ảo Java)** là môi trường thực thi định nghĩa cách nạp, kiểm tra và chạy bytecode của Java. JVM cung cấp một mô hình thực thi thống nhất để chương trình đã biên dịch có thể chạy trên nhiều hệ điều hành và kiến trúc phần cứng, miễn là môi trường đích có một JVM tương thích và đáp ứng các phụ thuộc của chương trình.

Khi viết chương trình Java, ta thường làm việc với mã nguồn `.java`. Trình biên dịch `javac` chuyển mã nguồn thành các tệp `.class` chứa bytecode và thông tin cấu trúc lớp. JVM đọc các tệp này, kiểm tra tính hợp lệ, nạp các lớp cần thiết rồi thực thi lệnh. Tùy cách triển khai, JVM có thể thông dịch bytecode hoặc biên dịch những đoạn mã được thực thi thường xuyên thành mã máy để chạy nhanh hơn.

JVM không phải là một bộ giả lập phần cứng đầy đủ và cũng không phải một ngôn ngữ lập trình. Đây là một máy trừu tượng được mô tả bởi **JVM Specification**. Các nhà cung cấp có thể xây dựng những triển khai khác nhau, miễn là tuân thủ đặc tả và các đặc tả nền tảng Java liên quan.

Một số triển khai JVM phổ biến là:

- **HotSpot**: triển khai được dùng rộng rãi trong các bản phân phối OpenJDK và Oracle JDK. HotSpot có trình thông dịch, các tầng biên dịch JIT và nhiều bộ thu gom rác.
- **Eclipse OpenJ9**: một triển khai JVM khác, chú trọng hiệu quả sử dụng bộ nhớ, thời gian khởi động và khả năng vận hành trong môi trường máy chủ.

Các chi tiết như thuật toán GC mặc định, cách tổ chức bộ nhớ nội bộ, chiến lược JIT và tùy chọn dòng lệnh có thể khác nhau giữa các triển khai hoặc phiên bản. Khi phân tích một ứng dụng, cần xác định đúng JDK/JVM đang chạy thay vì mặc định mọi JVM đều hoạt động giống hệt HotSpot.

## 2. Phân biệt JVM, JRE và JDK

Ba khái niệm này thường xuất hiện cùng nhau nhưng có vai trò khác nhau.

| Thành phần | Vai trò | Ví dụ thành phần đi kèm |
|---|---|---|
| JVM | Thực thi bytecode và cung cấp các cơ chế runtime theo đặc tả | Bộ nạp lớp, bộ thực thi, quản lý bộ nhớ, hỗ trợ luồng |
| JRE (Java Runtime Environment) | Môi trường cần thiết để chạy ứng dụng Java | JVM và các thư viện runtime |
| JDK (Java Development Kit) | Bộ công cụ để phát triển, biên dịch, kiểm tra và chạy ứng dụng Java | Runtime image, `javac`, `java`, `jar`, `javadoc`, `jcmd`, `jstack` và các công cụ khác |

Có thể hình dung quan hệ truyền thống như sau:

```text
JDK
├── Công cụ phát triển (javac, jar, javadoc, ...)
└── Môi trường chạy
    ├── JVM
    └── Thư viện Java runtime
```

Trong các bản phân phối Java hiện đại, cách đóng gói có thể khác cách phân phối JRE độc lập trước đây. Từ Java 9, JDK thường cung cấp runtime image và có thể tạo runtime image tùy chỉnh bằng `jlink`. Vì vậy, khi triển khai thực tế, hãy kiểm tra nội dung của bản phân phối đang sử dụng thay vì giả định luôn có một thư mục JRE riêng.

Điểm cần nhớ: `javac` là trình biên dịch mã nguồn Java; `java` là trình khởi chạy ứng dụng và JVM; còn JVM là thành phần thực thi bytecode bên trong môi trường chạy.

## 3. Từ mã nguồn đến lúc chương trình chạy

Quá trình chạy một ứng dụng Java có thể chia thành hai giai đoạn lớn: **biên dịch** và **thực thi**.

```mermaid
flowchart TD
    A[Ma nguon .java] --> B[Trinh bien dich javac]
    B --> C[Bytecode .class]
    C --> D[Dong goi JAR hoac module]
    D --> E[Lenh java khoi chay JVM]
    E --> F[Class Loader nap lop]
    F --> G[Kiem tra va lien ket lop]
    G --> H[Khoi tao lop]
    H --> I[Interpreter va JIT thuc thi bytecode]
    I --> J[He dieu hanh va CPU]
```

Ví dụ, tạo tệp `src/demo/Hello.java`:

```java
package demo;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chao JVM");
    }
}
```

Biên dịch và chạy từ thư mục dự án:

```bash
javac -d out src/demo/Hello.java
java -cp out demo.Hello
```

Lệnh đầu tạo `out/demo/Hello.class`. Lệnh thứ hai yêu cầu trình khởi chạy tìm lớp `demo.Hello` trên classpath, khởi tạo JVM nếu cần, sau đó gọi phương thức `main` làm điểm bắt đầu của ứng dụng theo quy tắc khởi chạy Java.

Tệp `.class` không chứa mã máy dành riêng cho một CPU cụ thể. Nó chứa bytecode cùng constant pool, thông tin phương thức, trường, thuộc tính và dữ liệu phục vụ việc liên kết, kiểm tra, gỡ lỗi. Có thể xem một phần bytecode bằng:

```bash
javap -c -classpath out demo.Hello
```

Lệnh này hữu ích khi muốn quan sát mã nguồn Java được biểu diễn thành các lệnh bytecode như thế nào. Bytecode là định dạng trung gian mà JVM hiểu; mã máy cuối cùng được tạo ra trong lúc chạy phụ thuộc vào triển khai JVM và kiến trúc máy đích.

## 4. Các công việc JVM đảm nhiệm khi chạy ứng dụng

JVM không chỉ đọc và chạy từng lệnh bytecode. Nó phối hợp nhiều cơ chế để biến một tập hợp lớp Java thành một tiến trình đang hoạt động.

### 4.1. Nạp, kiểm tra, liên kết và khởi tạo lớp

Khi ứng dụng cần một lớp, JVM sử dụng **Class Loader** để tìm bytecode và tạo biểu diễn lớp trong runtime. Quá trình vòng đời lớp thường được mô tả qua các bước:

1. **Loading – nạp lớp:** tìm dữ liệu định nghĩa lớp, đọc bytecode và tạo đối tượng biểu diễn lớp trong JVM.
2. **Verification – xác minh:** kiểm tra cấu trúc tệp lớp và bytecode có hợp lệ, có tuân thủ các ràng buộc an toàn của JVM hay không.
3. **Preparation – chuẩn bị:** cấp phát vùng lưu trữ cho các biến lớp và thiết lập giá trị mặc định theo quy tắc của JVM.
4. **Resolution – phân giải:** chuyển các tham chiếu ký hiệu trong constant pool thành tham chiếu trực tiếp mà runtime có thể sử dụng. Việc phân giải có thể diễn ra theo cách trì hoãn khi cần.
5. **Initialization – khởi tạo:** thực thi các bộ khởi tạo tĩnh và phép gán khởi tạo trường `static` theo thứ tự quy định.

Ba hoạt động verification, preparation và resolution hợp thành giai đoạn linking (liên kết). Trên thực tế, không phải lớp nào cũng được nạp ngay khi JVM khởi động; nhiều lớp chỉ được nạp khi có nhu cầu. Khởi tạo lớp cũng diễn ra khi gặp một hành động sử dụng chủ động theo quy tắc của Java, chẳng hạn tạo đối tượng hoặc gọi phương thức tĩnh.

Các bộ nạp lớp tích hợp thường được nhắc đến gồm:

- **Bootstrap Class Loader:** nạp các lớp nền tảng cốt lõi của Java.
- **Platform Class Loader:** nạp các lớp thuộc nền tảng Java.
- **Application Class Loader:** nạp các lớp ứng dụng từ classpath hoặc module path tương ứng.

Ứng dụng cũng có thể tạo class loader tùy chỉnh để nạp plugin, lớp từ vị trí riêng hoặc triển khai cơ chế cách ly. Cơ chế ủy quyền cho bộ nạp cha là quy ước phổ biến, nhưng ứng dụng tùy chỉnh có thể dùng chiến lược khác. Một lớp được nhận diện bởi **tên nhị phân và defining class loader** của nó; hai lớp cùng tên nhưng do hai class loader khác nhau định nghĩa vẫn có thể là hai kiểu khác nhau.

### 4.2. Quản lý các vùng dữ liệu runtime

JVM Specification mô tả những vùng dữ liệu được sử dụng trong quá trình thực thi. Một số vùng dùng chung cho toàn JVM, một số gắn với từng luồng.

```mermaid
flowchart TB
    subgraph Shared[Vung du lieu dung chung]
      H[Heap - doi tuong va mang]
      M[Method Area - thong tin lop va runtime constant pool]
      C[Code Cache - ma may JIT, tuy trien khai]
    end
    subgraph PerThread[Vung du lieu theo tung luong]
      P[PC Register]
      S[JVM Stack - cac stack frame]
      N[Native Method Stack]
    end
    S --> F[Frame: local variables, operand stack, lien ket dong]
```

| Vùng dữ liệu | Phạm vi | Vai trò |
|---|---|---|
| Heap | Dùng chung | Chứa các đối tượng và mảng được cấp phát trong runtime; là vùng chính mà garbage collector quản lý |
| Method Area | Dùng chung theo mô hình đặc tả | Lưu cấu trúc lớp, thông tin phương thức, runtime constant pool và dữ liệu liên quan |
| JVM Stack | Mỗi luồng | Lưu các stack frame của lời gọi phương thức; mỗi frame có local variables, operand stack và thông tin liên kết động |
| PC Register | Mỗi luồng | Theo dõi vị trí lệnh bytecode đang được thực thi trong luồng đó; với một số phương thức native, giá trị này không được xác định theo cách thông thường |
| Native Method Stack | Theo luồng hoặc theo cách triển khai | Hỗ trợ thực thi phương thức native |

**Heap** là vùng dễ được nhắc đến nhất khi nói về bộ nhớ Java. Đối tượng và mảng được cấp phát theo mô hình heap, và GC thu hồi các đối tượng không còn có thể truy cập theo quy tắc của bộ thu gom rác. Tham chiếu đến đối tượng có thể nằm trong biến cục bộ, trường của đối tượng hoặc vùng dữ liệu khác.

**JVM Stack** hoạt động theo các lời gọi phương thức. Mỗi lần gọi phương thức, JVM tạo một frame; khi phương thức kết thúc, frame tương ứng được loại bỏ. Frame chứa vùng biến cục bộ và operand stack dùng cho các phép tính bytecode. Nếu một luồng cần quá nhiều stack hoặc không thể cấp phát thêm stack, ứng dụng có thể gặp `StackOverflowError` hoặc lỗi cấp phát liên quan, tùy tình huống và triển khai.

**Method Area** là khái niệm của đặc tả JVM, không nên đồng nhất máy móc với một vùng bộ nhớ vật lý có cùng tên trong mọi JVM. Trong HotSpot, metadata của lớp thường được lưu trong **Metaspace**, nằm ngoài Java heap và sử dụng bộ nhớ native. Runtime constant pool là cấu trúc gắn với lớp hoặc interface, được xây dựng từ constant pool trong tệp class.

Ngoài các vùng trên, tiến trình Java còn có thể sử dụng bộ nhớ native cho mã JIT trong code cache, direct buffer, thư viện native, cấu trúc nội bộ của JVM và stack của luồng. Vì vậy, tổng RAM của tiến trình Java có thể lớn hơn đáng kể so với giá trị heap đang sử dụng. Khi điều tra thiếu bộ nhớ, không nên chỉ nhìn vào heap.

### 4.3. Thực thi bytecode bằng Interpreter và JIT

JVM có thể thực thi bytecode qua hai cơ chế phối hợp:

- **Interpreter (trình thông dịch):** đọc và thực thi bytecode. Cách này giúp chương trình bắt đầu chạy mà không cần biên dịch toàn bộ mã sang mã máy trước.
- **JIT (Just-In-Time compiler – trình biên dịch đúng lúc):** theo dõi hành vi chạy và biên dịch những đoạn mã phù hợp, thường là các phương thức hoặc vòng lặp được gọi nhiều lần, thành mã máy dành cho CPU hiện tại.

Trong HotSpot, quá trình biên dịch có thể diễn ra theo nhiều tầng. JVM thu thập thông tin như tần suất gọi, nhánh thường đi qua và kiểu dữ liệu thực tế để chọn tối ưu hóa. Mã đã biên dịch có thể chạy nhanh hơn bytecode được thông dịch, nhưng việc biên dịch cũng tiêu tốn CPU và bộ nhớ. Một số tối ưu hóa dựa trên giả định về hành vi thực tế; khi giả định không còn đúng, JVM có thể hủy tối ưu hóa (deoptimization) và quay lại mức thực thi phù hợp.

Điều này giải thích hiện tượng **warm-up**: một ứng dụng Java có thể có hiệu năng khác nhau trong giai đoạn mới khởi động và sau khi đã chạy một thời gian. Khi đo hiệu năng, cần xác định rõ đang đo thời gian khởi động, thời gian xử lý sau warm-up hay thông lượng ổn định. Kết quả của một lần chạy ngắn có thể không đại diện cho tải dài hạn.

### 4.4. Thu gom rác và quản lý bộ nhớ

Garbage Collector (GC) tìm các đối tượng không còn reachable từ những điểm bắt đầu được JVM xem là còn sống, thường gọi là **GC roots**, rồi thu hồi vùng nhớ của chúng theo thuật toán của bộ thu gom rác.

GC giúp lập trình viên không phải tự giải phóng từng đối tượng như trong một số mô hình quản lý bộ nhớ thủ công. Tuy vậy, GC không bảo đảm một đối tượng được thu hồi ngay khi biến tham chiếu ra khỏi phạm vi, cũng không bảo đảm một thời điểm thu gom cố định. Việc gọi `System.gc()` chỉ là một gợi ý cho JVM; JVM có thể bỏ qua hoặc xử lý theo chính sách của mình.

Các bộ thu gom rác có thể khác nhau về thông lượng, độ trễ, mức tiêu thụ CPU và cách sử dụng bộ nhớ. Ví dụ, các bản HotSpot hiện đại có thể cung cấp G1, Parallel, ZGC hoặc Shenandoah tùy phiên bản và nền tảng. Không có một bộ GC phù hợp nhất cho mọi ứng dụng: lựa chọn cần dựa trên mục tiêu độ trễ, thông lượng, kích thước heap, tải cấp phát và kết quả đo.

GC chủ yếu quản lý đối tượng trên heap. Nó không thay thế việc đóng file, socket, kết nối cơ sở dữ liệu, khóa hay các tài nguyên hệ điều hành khác. Những tài nguyên này cần được giải phóng rõ ràng bằng `try-with-resources`, `close()` hoặc cơ chế quản lý vòng đời tương ứng.

### 4.5. Quản lý luồng và đồng bộ hóa

JVM hỗ trợ mô hình luồng Java, cơ chế đồng bộ hóa và Java Memory Model (JMM). Những cơ chế như `synchronized`, `volatile`, `wait()` và `notify()` quy định cách các luồng phối hợp và cách những thay đổi dữ liệu được nhìn thấy giữa các luồng.

Trên các JVM hiện đại, platform thread thường được ánh xạ tương ứng với luồng của hệ điều hành. Từ Java 21, virtual thread cung cấp một cách triển khai luồng nhẹ hơn, do runtime Java lập lịch trên một tập platform thread. Cách ánh xạ và chi tiết lập lịch phụ thuộc phiên bản Java và triển khai JVM.

JVM hỗ trợ thực thi đồng thời, nhưng không tự động làm cho chương trình đa luồng trở nên đúng. Tranh chấp dữ liệu, deadlock, starvation và lỗi visibility vẫn có thể xảy ra nếu chương trình thiết kế đồng bộ hóa không đúng. Thread dump là một công cụ quan trọng để quan sát trạng thái luồng, stack trace và một số tình huống khóa khi ứng dụng gặp vấn đề.

### 4.6. Kết nối với mã native và hệ điều hành

Java cung cấp JNI (Java Native Interface) và các cơ chế liên quan để gọi mã native, thường được viết bằng C hoặc C++. Thư viện native có thể dùng để tích hợp hệ thống cũ, gọi API hệ điều hành hoặc xử lý tác vụ đặc thù.

Khi đi qua ranh giới native, chương trình có thêm phụ thuộc vào kiến trúc CPU, hệ điều hành, ABI và phiên bản thư viện. Lỗi trong mã native cũng có thể làm hỏng tiến trình JVM hoặc gây crash, bởi mã native không được JVM kiểm soát an toàn như bytecode Java. Đây là một trong những lý do khiến khả năng chạy đa nền tảng luôn đi kèm điều kiện về phụ thuộc và môi trường triển khai.

## 5. Vì sao JVM giúp Java có tính đa nền tảng?

Mã nguồn Java được biên dịch thành bytecode theo định dạng chung. Mỗi hệ điều hành và kiến trúc phần cứng cần một triển khai JVM phù hợp để đọc và thực thi bytecode đó. Do đó, cùng một tệp `.class` có thể chạy trên nhiều môi trường mà không cần biên dịch lại mã nguồn cho từng CPU, nếu các môi trường tương thích.

Đây là cơ sở của khẩu hiệu “Write Once, Run Anywhere”. Tuy nhiên, tính di động không phải cam kết tuyệt đối. Ứng dụng vẫn có thể phụ thuộc vào:

- Phiên bản Java hoặc API cụ thể; một class file mới có thể không chạy trên JVM cũ hơn.
- Thư viện native, lệnh hệ điều hành, đường dẫn file, quyền truy cập và biến môi trường.
- Khác biệt về charset, múi giờ, locale, hệ thống file hoặc hành vi phụ thuộc nền tảng.
- Module, classpath, cấu hình runtime và các thư viện bên ngoài.

Vì vậy, cần kiểm tra phiên bản runtime mục tiêu, đóng gói đúng thư viện và chạy kiểm thử trên những môi trường mà ứng dụng sẽ hỗ trợ.

## 6. JVM liên quan thế nào đến các lỗi runtime?

Hiểu vai trò của từng thành phần giúp khoanh vùng vấn đề nhanh hơn. Một số ví dụ thường gặp:

| Triệu chứng hoặc lỗi | Khu vực cần xem xét | Hướng kiểm tra ban đầu |
|---|---|---|
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Classpath/module path, class loader, quá trình nạp hoặc khởi tạo lớp | Kiểm tra artifact, dependency, cấu hình classpath và log khởi tạo lớp |
| `UnsupportedClassVersionError` | Phiên bản bytecode và phiên bản JVM | Kiểm tra JDK biên dịch và JRE/JVM dùng để chạy |
| `OutOfMemoryError: Java heap space` | Heap và khả năng giữ tham chiếu | Xem GC log, heap dump, retained objects và đường dẫn tham chiếu |
| `OutOfMemoryError: Metaspace` | Metadata lớp trong triển khai như HotSpot | Kiểm tra số lượng lớp được nạp, class loader có bị giữ lại hay không và cấu hình Metaspace |
| CPU tăng cao hoặc phản hồi chậm | Mã ứng dụng, GC, JIT, khóa hoặc I/O | Kết hợp thread dump, JFR, GC log và số liệu hệ thống |
| Deadlock hoặc nhiều luồng chờ | Đồng bộ hóa và thứ tự lấy khóa | Lấy thread dump và kiểm tra chuỗi khóa cùng stack trace |
| Tiến trình dùng RAM cao nhưng heap không cao | Native memory, direct buffer, thread stack, code cache hoặc thư viện native | Đo bộ nhớ tiến trình và dùng công cụ phù hợp với JVM đang chạy |

Không nên kết luận nguyên nhân chỉ từ tên lỗi. Ví dụ, `OutOfMemoryError` có nhiều dạng; heap dump có thể hữu ích với lỗi heap nhưng không tự giải thích mọi trường hợp thiếu native memory.

## 7. Những công cụ quan sát JVM cần biết

Các công cụ dưới đây là điểm bắt đầu để quan sát runtime. Tùy JDK, nhà cung cấp và cấu hình, một số tùy chọn có thể khác nhau.

| Công cụ hoặc dữ liệu | Câu hỏi có thể trả lời |
|---|---|
| `java -version` | Ứng dụng đang dùng phiên bản Java nào khi chạy lệnh này? |
| `jcmd <pid> VM.version` và `jcmd <pid> VM.flags` | JVM của tiến trình có phiên bản và các cờ khởi chạy nào? |
| GC log | GC diễn ra khi nào, mất bao lâu, heap thay đổi ra sao và có dấu hiệu áp lực cấp phát hay không? |
| Thread dump (`jcmd <pid> Thread.print` hoặc công cụ tương ứng) | Luồng đang chạy, chờ, bị khóa hay mắc deadlock ở đâu? |
| Heap dump | Những đối tượng nào đang giữ nhiều bộ nhớ và đường tham chiếu nào khiến chúng còn sống? |
| Java Flight Recorder (JFR) | CPU, cấp phát đối tượng, khóa, GC, I/O và các sự kiện runtime diễn biến ra sao theo thời gian? |

Ví dụ bật GC log theo cú pháp unified logging của JDK 9 trở lên:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Các tùy chọn ghi log của JDK 8 khác với unified logging ở JDK 9+. Cần dùng cú pháp phù hợp với runtime thực tế. GC log có thể giúp nhận biết thời gian tạm dừng, tần suất thu gom và xu hướng sử dụng heap, nhưng cần đọc cùng tải ứng dụng và các chỉ số khác.

JFR có thể ghi nhận sự kiện runtime với chi phí thường phù hợp cho quan sát trong môi trường chạy thật, nhưng cấu hình và mức chi tiết cần được chọn theo mục tiêu điều tra. Có thể bắt đầu kiểm tra công cụ và lệnh hỗ trợ bằng `jcmd <pid> help` trên JDK tương ứng.

Trong các bài tiếp theo của module, những khái niệm này sẽ được đào sâu qua class loading, bytecode/JIT, vùng nhớ, GC, luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và JFR để giải thích vấn đề runtime.

## 8. Một số hiểu lầm thường gặp

- **“Java chạy trực tiếp trên JVM nên không liên quan đến hệ điều hành.”** JVM vẫn là một tiến trình chạy trên hệ điều hành, sử dụng CPU, bộ nhớ, luồng và các dịch vụ hệ thống.
- **“Bytecode giống nhau nghĩa là hiệu năng giống nhau.”** Hiệu năng còn phụ thuộc JVM, JIT, GC, CPU, hệ điều hành, cấu hình và đặc điểm tải.
- **“GC sẽ giải phóng mọi tài nguyên.”** GC quản lý vòng đời bộ nhớ đối tượng; file, socket và kết nối cần được đóng theo cách rõ ràng.
- **“Heap là toàn bộ bộ nhớ của tiến trình Java.”** Tiến trình còn dùng Metaspace, thread stack, direct/native memory, code cache và các vùng native khác.
- **“JVM nào cũng có cùng tùy chọn và cùng GC mặc định.”** Cần kiểm tra nhà cung cấp, phiên bản và cờ khởi chạy thực tế.
- **“Có JVM là mọi chương trình Java đều chạy được.”** Chương trình còn cần API tương thích, dependency đầy đủ và môi trường đáp ứng các giả định nền tảng.

## 9. Tự kiểm tra kiến thức

1. JVM khác JDK ở điểm nào? Thành phần nào biên dịch tệp `.java` thành bytecode?
2. Vì sao tệp `.class` có thể chạy trên nhiều hệ điều hành mà không cần chứa mã máy riêng cho từng CPU?
3. Nêu thứ tự các giai đoạn chính trong vòng đời nạp và khởi tạo một lớp.
4. Heap, JVM Stack và Metaspace khác nhau thế nào về mục đích và phạm vi quản lý?
5. Interpreter và JIT phối hợp ra sao? Vì sao hiệu năng ứng dụng có thể thay đổi sau warm-up?
6. Vì sao GC không thay thế việc đóng file hoặc socket?
7. Khi ứng dụng dùng RAM cao nhưng heap không cao, cần xem xét những vùng bộ nhớ nào?
8. Trong trường hợp CPU cao, deadlock hoặc nghi ngờ rò rỉ bộ nhớ, GC log, thread dump, heap dump và JFR cung cấp những loại bằng chứng nào?

## 10. Ghi nhớ

JVM là máy thực thi bytecode theo một đặc tả chung. Trong một tiến trình Java, nó phối hợp nạp và liên kết lớp, tổ chức vùng dữ liệu runtime, thực thi bytecode bằng interpreter/JIT, thu gom rác, hỗ trợ luồng và kết nối với hệ điều hành hoặc mã native. Nắm được bức tranh tổng thể này giúp xác định thành phần cần quan sát khi ứng dụng gặp lỗi, đồng thời tạo nền tảng để học sâu từng cơ chế runtime trong module.
