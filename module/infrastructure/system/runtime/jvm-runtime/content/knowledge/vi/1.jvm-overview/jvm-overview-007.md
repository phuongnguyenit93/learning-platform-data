# Các thuật ngữ cốt lõi: bytecode, class loading, JIT, heap và GC

Khi một chương trình Java chạy, JVM tiếp nhận các tệp lớp, nạp định nghĩa kiểu, thực thi bytecode, tối ưu những đoạn mã phù hợp và quản lý bộ nhớ của các đối tượng. Năm thuật ngữ **bytecode**, **class loading**, **JIT**, **heap** và **GC** mô tả những phần liên kết chặt chẽ trong chu trình đó.

Hiểu đúng các thuật ngữ này giúp ta đọc log JVM, giải thích thời gian khởi động, phân tích mức sử dụng bộ nhớ và xác định nguyên nhân của những lỗi như `ClassNotFoundException`, `OutOfMemoryError` hay `StackOverflowError`. Bài học cũng phân biệt những khái niệm do đặc tả JVM định nghĩa với cách một JVM cụ thể, chẳng hạn HotSpot, triển khai chúng.

## 1. Bức tranh tổng thể về JVM

JVM (Java Virtual Machine) là máy tính trừu tượng được đặc tả để thực thi chương trình Java đã biên dịch và các ngôn ngữ khác tạo ra class file tương thích. Một JVM thực tế là một triển khai của đặc tả đó. HotSpot là một triển khai phổ biến trong các bản phân phối OpenJDK, nhưng không phải mọi JVM đều có cùng cấu trúc nội bộ hoặc cùng thuật toán tối ưu.

Một chương trình Java thường đi qua luồng khái quát sau:

```mermaid
flowchart TD
    A[Mã nguồn Java] --> B[Compiler tạo class file]
    B --> C[Bytecode và metadata]
    C --> D[Class loading]
    D --> E[Verification và linking]
    E --> F[Initialization]
    F --> G[Thực thi bytecode]
    G --> H{Mã đủ nóng hoặc có lợi để tối ưu?}
    H -- Chưa --> G
    H -- Có --> I[JIT biên dịch thành mã máy]
    I --> J[Thực thi mã máy đã tối ưu]
    G --> K[Đối tượng được cấp phát trên heap]
    J --> K
    K --> L[GC thu hồi đối tượng không còn reachable]
    L --> G
```

Sơ đồ thể hiện mối liên hệ, không phải thứ tự cứng cho mọi lệnh. Việc nạp lớp có thể diễn ra khi chương trình cần một kiểu; JIT có thể biên dịch trong lúc ứng dụng đang chạy; GC hoạt động theo nhu cầu và chính sách của collector. Một chương trình cũng có thể kết thúc trước khi một số lớp được nạp hoặc trước khi một số phương thức được JIT biên dịch.

## 2. Bytecode: định dạng lệnh trung gian của JVM

### 2.1 Bytecode là gì?

Bytecode là tập lệnh của máy ảo Java. Compiler như `javac` chuyển mã nguồn Java thành class file chứa bytecode và metadata mô tả lớp, trường, phương thức, kiểu dữ liệu, constant pool cùng các thuộc tính khác.

Bytecode không phải mã máy dành riêng cho một CPU như x86-64 hay AArch64. Một class file hợp lệ có thể được thực thi trên các hệ điều hành và kiến trúc khác nhau nếu có JVM tương thích với phiên bản class file và các thư viện cần thiết.

Ví dụ, mã nguồn:

```java
public class PriceCalculator {
    public int total(int price, int quantity) {
        return price * quantity;
    }
}
```

có thể được biên dịch và xem bytecode bằng:

```bash
javac PriceCalculator.java
javap -c -v PriceCalculator
```

Phần bytecode của phương thức `total` có thể tương tự:

```text
public int total(int, int);
  Code:
     0: iload_1
     1: iload_2
     2: imul
     3: ireturn
```

Các lệnh trên lần lượt đưa hai giá trị `int` từ biến cục bộ lên operand stack, nhân chúng và trả kết quả. Đây là cách JVM mô tả thao tác ở cấp máy ảo; CPU không trực tiếp hiểu các opcode `iload_1` hay `imul`.

### 2.2 Class file chứa gì?

Class file có cấu trúc nhị phân theo định dạng được đặc tả. Các phần quan trọng gồm:

| Thành phần | Vai trò |
|---|---|
| Magic number và version | Nhận diện class file và phiên bản định dạng. |
| Constant pool | Chứa hằng số và symbolic reference đến lớp, field, method, tên và descriptor. |
| Access flags, this class, super class | Mô tả quyền truy cập, lớp hiện tại và lớp cha. |
| Interfaces, fields, methods | Khai báo interface, trường và phương thức. |
| Code attribute | Chứa bytecode, giới hạn stack/local variables và bảng exception handler của phương thức. |
| Các attribute khác | Có thể chứa annotation, generic signature, debug information, bootstrap method và metadata phục vụ runtime. |

Compiler có thể thay đổi bytecode giữa các phiên bản dù mã nguồn nhìn giống nhau. Bytecode cũng có thể được framework hoặc Java agent biến đổi trước khi JVM định nghĩa lớp. Vì vậy, khi điều tra hành vi bất thường, `javap -c -v` giúp xem nội dung class file thực tế thay vì suy đoán từ mã nguồn.

### 2.3 Bytecode có cần JIT mới chạy được không?

Không. JVM có thể thực thi bytecode bằng interpreter. JIT là một cơ chế tối ưu bổ sung: nó biên dịch một số đoạn bytecode thành mã máy để những lần thực thi tiếp theo có thể nhanh hơn. Do đó, bytecode là đầu vào chuẩn của JVM; mã máy JIT là một dạng mã thực thi được tạo ra trong runtime.

## 3. Class loading: tìm và đưa lớp vào runtime

### 3.1 Nạp lớp làm gì?

Class loading là quá trình JVM tìm biểu diễn nhị phân của một kiểu và tạo định nghĩa lớp trong runtime. Đối với lớp thông thường, một `ClassLoader` chịu trách nhiệm tìm bytecode từ nguồn như thư mục, JAR, module, mạng hoặc bộ nhớ rồi yêu cầu JVM định nghĩa lớp.

Một class file nằm trong JAR chưa chắc đã được nạp. JVM thường chỉ nạp lớp khi có yêu cầu sử dụng kiểu đó. Ngược lại, một lớp có thể được nạp trước khi chương trình tạo instance hoặc thực thi phương thức của lớp.

### 3.2 Các class loader chính

Trong các JDK hiện đại, có thể gặp các loader sau:

| Loader | Vai trò |
|---|---|
| Bootstrap ClassLoader | Nạp các lớp cốt lõi của nền tảng Java. Đây là thành phần được JVM triển khai đặc biệt; `Class.getClassLoader()` trả về `null` với lớp do bootstrap loader định nghĩa. |
| Platform ClassLoader | Nạp các lớp nền tảng thuộc các module mà bootstrap loader không nạp. API lấy loader này có từ Java 9. |
| Application/System ClassLoader | Nạp các lớp ứng dụng theo classpath hoặc module path. Có thể truy cập qua `ClassLoader.getSystemClassLoader()`. |
| Custom ClassLoader | Cho phép ứng dụng hoặc framework nạp lớp theo nguồn và chính sách riêng, ví dụ plugin loader. |

Theo cơ chế parent delegation mặc định, loader con hỏi loader cha trước. Nếu cha không tìm thấy lớp, loader con mới tự tìm. Một số hệ thống plugin hoặc máy chủ ứng dụng dùng child-first trong phạm vi có kiểm soát để cô lập thư viện.

Một custom loader thường ghi đè `findClass` và gọi `defineClass`:

```java
@Override
protected Class<?> findClass(String name)
        throws ClassNotFoundException {
    byte[] bytes = readBytecode(name);
    if (bytes == null) {
        throw new ClassNotFoundException(name);
    }
    return defineClass(name, bytes, 0, bytes.length);
}
```

Đoạn `readBytecode` là phần ứng dụng tự triển khai để lấy bytecode. `defineClass` yêu cầu JVM tạo định nghĩa từ class file hợp lệ.

### 3.3 Nạp, liên kết và khởi tạo là ba việc khác nhau

Sau khi nạp, lớp còn trải qua các hoạt động liên kết và khởi tạo:

1. **Verification:** kiểm tra cấu trúc class file, bytecode và các ràng buộc kiểu/an toàn.
2. **Preparation:** tạo vùng lưu trữ cho field `static` và đặt giá trị mặc định; hằng có thuộc tính `ConstantValue` được xử lý theo quy tắc của class file.
3. **Resolution:** giải quyết symbolic reference đến lớp, field hoặc method. JVM có thể làm sớm hoặc trì hoãn đến khi tham chiếu được dùng.
4. **Initialization:** thực thi mã khởi tạo lớp, thường là phương thức `<clinit>` do compiler tạo từ initializer của field `static` và khối `static`.

Ví dụ:

```java
class RuntimeConfig {
    static int limit = calculateLimit();

    static {
        System.out.println("RuntimeConfig initialized");
    }

    static int calculateLimit() {
        return 500;
    }
}
```

Việc nạp `RuntimeConfig` không tự động có nghĩa khối `static` đã chạy. Khởi tạo xảy ra khi có một thao tác chủ động theo quy tắc JVM, chẳng hạn tạo instance, gọi phương thức `static`, truy cập field `static` cần khởi tạo hoặc dùng `Class.forName` với chế độ khởi tạo mặc định.

Danh tính runtime của một lớp được xác định bởi tên nhị phân và defining class loader. Hai loader khác nhau có thể định nghĩa hai lớp cùng tên nhưng JVM xem đó là hai kiểu khác nhau. Đây là nguyên nhân thường gặp của `ClassCastException` trong hệ thống plugin.

## 4. JIT: biên dịch trong lúc chương trình chạy

### 4.1 Tại sao cần JIT?

Interpreter có thể bắt đầu thực thi bytecode mà không cần biên dịch toàn bộ chương trình trước. Cách này giúp JVM khởi động và chạy được sớm, nhưng lặp lại việc diễn giải lệnh có thể tốn chi phí. JIT (Just-In-Time compiler) biên dịch các đoạn mã được thực thi nhiều hoặc được đánh giá là có lợi để tối ưu thành mã máy của CPU hiện tại.

JIT tạo ra một thỏa hiệp giữa thời gian khởi động và tốc độ chạy dài hạn. Một ứng dụng chạy trong thời gian ngắn có thể kết thúc trước khi nhiều phương thức được biên dịch. Một dịch vụ chạy lâu thường có cơ hội thu thập profile và tối ưu các đường chạy nóng.

### 4.2 Interpreter, profiling và mã máy

Trong HotSpot với tiered compilation, một phương thức có thể đi qua nhiều mức thực thi. Diễn giải đơn giản:

```mermaid
flowchart TD
    A[Phương thức được gọi] --> B[Interpreter thực thi bytecode]
    B --> C[Thu thập thông tin thực thi]
    C --> D{Có đáng biên dịch?}
    D -- Chưa --> B
    D -- Có --> E[Compiler mức thấp tối ưu nhanh]
    E --> F[Thực thi mã máy]
    F --> G{Có đủ profile để tối ưu sâu?}
    G -- Có --> H[Compiler tối ưu sâu]
    G -- Chưa --> F
    H --> I[Mã máy được tối ưu hơn]
```

HotSpot thường dùng C1 cho các mức biên dịch nhanh hơn và C2 cho tối ưu sâu hơn trong cấu hình tiered phù hợp. Đây là chi tiết của HotSpot; đặc tả JVM không bắt buộc mọi triển khai phải có hai compiler này hoặc dùng cùng chiến lược.

JIT dựa trên thông tin runtime như nhánh nào thường được chọn, kiểu đối tượng thường xuất hiện và phương thức nào được gọi nhiều. Với profile đó, compiler có thể inline lời gọi phương thức, loại bỏ kiểm tra dư thừa, tối ưu vòng lặp hoặc thực hiện escape analysis để giảm cấp phát không cần thiết.

### 4.3 Deoptimization và Code Cache

Một tối ưu có thể dựa trên giả định hợp lý từ profile, nhưng giả định ấy có thể không còn đúng. Khi điều kiện runtime thay đổi, JVM có thể deoptimize: rời mã máy tối ưu, khôi phục trạng thái phù hợp và tiếp tục thực thi bằng mức mã khác. Đây là cơ chế giúp JVM vừa tối ưu mạnh vừa giữ đúng ngữ nghĩa chương trình.

Trong HotSpot, mã máy JIT được lưu trong **Code Cache**. Code Cache có dung lượng hữu hạn; nếu cạn hoặc phân vùng phù hợp không còn chỗ, JVM có thể gặp vấn đề biên dịch mã hoặc hiệu năng. Code Cache là vùng bộ nhớ riêng, không đồng nghĩa với Java heap.

### 4.4 Vì sao có hiện tượng warm-up?

Lúc mới khởi động, JVM chưa có nhiều dữ liệu profile và một số phương thức còn chạy bằng interpreter hoặc mức biên dịch thấp. Khi tải tăng và các đường chạy nóng được nhận diện, JIT có thể biên dịch và tối ưu chúng. Vì thế hiệu năng đo ở vài giây đầu có thể khác đáng kể so với trạng thái ổn định.

Khi benchmark Java, cần cân nhắc warm-up, số lần lặp, fork JVM và biến thiên môi trường. Nếu đo ngay một lần gọi, kết quả có thể phản ánh chi phí khởi động hoặc biên dịch thay vì chi phí ổn định của thao tác.

## 5. Heap: vùng nhớ cho đối tượng và mảng

### 5.1 Heap là gì?

Heap là vùng nhớ runtime được chia sẻ giữa các thread, dùng để cấp phát đối tượng và mảng. Khi chương trình gọi `new`, JVM cấp phát một đối tượng trên heap theo cách triển khai cụ thể. Biến cục bộ có thể giữ reference đến đối tượng đó, nhưng reference và đối tượng được lưu ở đâu là hai câu hỏi khác nhau.

Ví dụ:

```java
class Customer {
    String name;

    Customer(String name) {
        this.name = name;
    }
}

void process() {
    Customer customer = new Customer("Lan");
    System.out.println(customer.name);
}
```

`customer` là biến cục bộ trong frame của thread đang chạy phương thức. Đối tượng `Customer` và đối tượng `String` mà field `name` tham chiếu đến được quản lý trên heap trong mô hình Java thông thường. Khi phương thức kết thúc, biến cục bộ không còn tồn tại trong frame; đối tượng có thể được GC thu hồi nếu không còn đường tham chiếu reachable nào khác.

JIT có thể tối ưu cách biểu diễn hoặc loại bỏ một số cấp phát khi chứng minh được điều đó an toàn. Vì vậy, ví dụ trên mô tả mô hình ngôn ngữ và runtime ở mức khái niệm, không khẳng định mọi lần `new` luôn tương ứng với một lần cấp phát vật lý dễ quan sát trên heap.

### 5.2 Heap khác stack và Metaspace thế nào?

| Vùng nhớ | Phạm vi và dữ liệu chính | Lỗi có thể gặp |
|---|---|---|
| Java heap | Chia sẻ giữa các thread; chứa object và array. | `OutOfMemoryError: Java heap space` |
| Java stack | Mỗi thread có stack riêng; mỗi lần gọi phương thức tạo frame chứa local variables, operand stack và dữ liệu phục vụ lời gọi. | `StackOverflowError`; hoặc không tạo được stack mới khi tạo thread trong một số trường hợp. |
| Metaspace trong HotSpot | Native memory dùng cho class metadata. | `OutOfMemoryError: Metaspace` |
| Code Cache trong HotSpot | Mã máy do JIT tạo ra. | Có thể có thông báo liên quan đến Code Cache đầy và ảnh hưởng hoạt động biên dịch. |
| Native memory khác | Có thể gồm direct buffer, JNI allocation, cấu trúc nội bộ JVM và stack native. | `OutOfMemoryError` liên quan native memory hoặc lỗi cấp phát native. |

Đặc tả JVM còn mô tả **method area** như một vùng logic dùng chung để lưu cấu trúc theo lớp, runtime constant pool, dữ liệu field/method và mã của phương thức. Method area là khái niệm của đặc tả, không phải tên một vùng cấp phát native bắt buộc. Trong HotSpot, phần lớn class metadata liên quan được quản lý trong Metaspace; đối tượng `java.lang.Class` tương ứng (class mirror) nằm trên Java heap.

Đặc tả JVM mô tả các vùng runtime ở mức hành vi. Metaspace và Code Cache là cách tổ chức của HotSpot; không nên mặc định mọi JVM có các vùng với cùng tên hoặc cùng cách quản lý.

### 5.3 Heap có thể được tổ chức ra sao?

Nhiều garbage collector sử dụng một dạng tổ chức theo thế hệ vì quan sát thực tế cho thấy nhiều đối tượng có vòng đời ngắn. Trong mô hình generational quen thuộc:

- **Young generation** chứa các đối tượng mới cấp phát. Một số collector chia vùng này thành Eden và survivor spaces.
- **Old generation** giữ các đối tượng sống lâu hơn sau một hoặc nhiều lần thu gom.

Đây là mô hình phổ biến, không phải yêu cầu bắt buộc của mọi collector. Cách phân vùng, di chuyển đối tượng và tên gọi phụ thuộc collector. Ví dụ, G1 chia heap thành các region và phân loại region theo vai trò; không nên hiểu heap G1 chỉ là hai khối contiguous cố định.

HotSpot thường cấp phát nhanh bằng Thread-Local Allocation Buffer (TLAB): mỗi thread lấy một vùng nhỏ trong heap để cấp phát object mà ít phải tranh chấp khóa toàn cục. TLAB là tối ưu triển khai; chương trình Java không cần quản lý trực tiếp vùng này.

## 6. GC: tự động thu hồi bộ nhớ không còn sử dụng

### 6.1 GC giải quyết vấn đề gì?

Garbage Collection (GC) là cơ chế quản lý và thu hồi vùng nhớ heap đang được các đối tượng không còn reachable chiếm giữ. Thay vì yêu cầu lập trình viên giải phóng từng object, JVM xác định những đối tượng còn có thể được chương trình truy cập và thu hồi phần còn lại theo chính sách của collector.

GC không dựa đơn giản vào việc đếm số reference. Hai đối tượng có thể tham chiếu vòng tròn đến nhau nhưng cả hai vẫn không reachable từ chương trình. Collector kiểu tracing có thể nhận ra toàn bộ nhóm đối tượng đó không còn đường đi từ GC roots và thu hồi chúng.

### 6.2 Reachability và GC roots

Một đối tượng còn sống nếu có thể đi theo chuỗi tham chiếu từ một GC root đến đối tượng đó. Những nguồn thường được xem là roots bao gồm:

- Reference đang được giữ trong stack của các thread đang hoạt động.
- Reference từ các field `static` hoặc cấu trúc runtime đang được JVM giữ.
- JNI global reference và một số reference nội bộ do JVM quản lý.
- Các đối tượng khác đã được xác định là reachable từ roots.

Ví dụ:

```java
Customer first = new Customer("An");
Customer second = new Customer("Binh");

first.name = "An updated";
second = null;
```

Trong phạm vi phương thức còn hoạt động, `first` vẫn giữ đường tham chiếu đến đối tượng thứ nhất. Sau khi gán `second = null`, đối tượng thứ hai có thể trở thành unreachable nếu không còn reference nào khác đến nó. GC có thể thu hồi đối tượng đó ở một chu kỳ phù hợp; việc thu hồi không nhất thiết diễn ra ngay tại dòng lệnh gán `null`.

```mermaid
flowchart TD
    R[GC roots: thread stack, static, JNI...] --> A[Customer A]
    A --> C[Address]
    D[Customer B: không còn reachable]
    style D stroke-dasharray: 5 5
```

Trong sơ đồ, nhóm B không còn đường tham chiếu từ root nên có thể được thu hồi. Chu trình tham chiếu bên trong nhóm không làm nó sống lại.

### 6.3 Các bước GC ở mức khái niệm

Một collector tracing thường cần xác định tập đối tượng reachable, sau đó thu hồi hoặc tái sử dụng vùng nhớ không còn cần thiết. Tùy thuật toán, nó có thể:

1. **Mark:** đánh dấu các đối tượng reachable từ roots.
2. **Sweep:** thu hồi vùng nhớ của đối tượng không được đánh dấu.
3. **Compact hoặc copy:** di chuyển đối tượng còn sống để giảm phân mảnh hoặc gom chúng vào vùng khác.

Không phải mọi collector đều chạy ba bước theo đúng một chuỗi hoặc dừng toàn bộ ứng dụng cho mọi bước. Có collector thực hiện một số công việc đồng thời với ứng dụng, có collector di chuyển object, có collector chia công việc thành nhiều phase. Một số phase vẫn cần tạm dừng các thread ứng dụng để có trạng thái nhất quán.

### 6.4 Minor, major và full GC

Trong các hệ thống có phân thế hệ, thuật ngữ **young/minor collection** thường chỉ lần thu gom tập trung vào vùng đối tượng trẻ. **Old/major collection** thường nói đến việc thu gom vùng đối tượng già. **Full GC** thường chỉ chu kỳ thu gom rộng hơn, có thể bao gồm nhiều vùng heap và một số công việc liên quan class metadata.

Các tên gọi và phạm vi chính xác có thể khác giữa collector và phiên bản JVM. Khi đọc log, cần xem tên collector, phase và vùng được thu gom thay vì chỉ dựa vào chữ “major” hoặc “full”.

### 6.5 Stop-the-world và concurrent GC

Một số công việc GC cần tạm dừng các thread ứng dụng, gọi là **stop-the-world (STW) pause**. Trong khoảng pause, ứng dụng không tiếp tục thực thi Java code bình thường. Collector tối ưu cho độ trễ cố gắng giới hạn pause hoặc thực hiện nhiều công việc đồng thời hơn; collector tối ưu thông lượng có thể chấp nhận pause dài hơn để giảm chi phí tổng thể.

Các mục tiêu thường có sự đánh đổi:

| Mục tiêu | Ý nghĩa vận hành |
|---|---|
| Throughput | Tỷ lệ thời gian CPU dành cho ứng dụng so với tổng thời gian chạy. |
| Latency / pause time | Thời gian ứng dụng bị dừng hoặc độ trễ người dùng quan sát được. |
| Footprint | Lượng heap và native memory cần dùng để đạt hành vi mong muốn. |

Không có một collector tối ưu cho mọi ứng dụng. Lựa chọn phụ thuộc kích thước heap, tốc độ cấp phát, tỷ lệ object sống lâu, số CPU, giới hạn độ trễ và ngân sách bộ nhớ.

### 6.6 GC không thay thế quản lý tài nguyên bên ngoài heap

GC quản lý bộ nhớ của đối tượng Java, nhưng không đảm bảo file, socket, database connection, lock hay tài nguyên native được giải phóng đúng thời điểm. Với tài nguyên có vòng đời rõ ràng, hãy đóng tường minh, thường qua `try-with-resources`:

```java
try (var input = java.nio.file.Files.newInputStream(path)) {
    // Đọc dữ liệu từ input.
}
// close() được gọi tự động khi rời khỏi khối try.
```

Một object wrapper có thể trở thành unreachable nhưng file descriptor hoặc kết nối bên ngoài cần được đóng ngay sau khi sử dụng. Không nên dùng GC như cơ chế đóng tài nguyên chính.

## 7. Quan sát năm khái niệm trong một ứng dụng

### 7.1 Xem bytecode

```bash
javac -g PriceCalculator.java
javap -c -v PriceCalculator
```

`javap` giúp kiểm tra opcode, constant pool, descriptor, phiên bản class file và các thuộc tính. Khi một framework sinh hoặc biến đổi class, hãy kiểm tra đúng artifact được nạp trong runtime.

### 7.2 Theo dõi class loading

Với JDK hiện đại, bật Unified Logging khi khởi chạy:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

Log này giúp xác định lớp nào được nạp, lớp nào được unload và đôi khi cho biết nguồn hoặc loader tùy phiên bản JDK. Với JDK cũ, có thể dùng `-verbose:class`.

### 7.3 Theo dõi GC

Có thể bật log GC và các tag liên quan:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

Khi đọc log, hãy quan sát loại collection, thời gian pause, dung lượng heap trước/sau GC, tốc độ cấp phát, vùng heap được thu gom và tần suất các chu kỳ. Một con số heap sau GC riêng lẻ chưa đủ để kết luận có memory leak.

### 7.4 Kiểm tra heap và tiến trình

Một số lệnh `jcmd` hữu ích trên các JDK hỗ trợ:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> VM.flags
```

`GC.heap_info` hiển thị thông tin heap; `GC.class_histogram` thống kê số lượng và dung lượng instance theo lớp; `VM.flags` cho biết các cờ JVM đang áp dụng. Tên lệnh và mức hỗ trợ có thể thay đổi theo phiên bản hoặc bản phân phối; dùng `jcmd <pid> help` để kiểm tra.

Java Flight Recorder (JFR) có thể ghi nhận allocation, GC pause, class loading, thread và nhiều sự kiện runtime khác. Khi kết hợp timeline JFR với GC log, ta có thể tìm xem pause dài xuất hiện cùng đợt allocation tăng, tải CPU cao hay hoạt động nạp lớp bất thường.

## 8. Các lỗi thường gặp và cách đọc dấu hiệu

| Dấu hiệu | Có thể liên quan | Cách bắt đầu điều tra |
|---|---|---|
| `ClassNotFoundException` | Class loading | Kiểm tra tên nhị phân, loader, classpath/module path và nguồn bytecode. |
| `UnsupportedClassVersionError` | Bytecode/class file | Đối chiếu phiên bản JDK biên dịch với JVM runtime. |
| `ClassCastException` với hai lớp cùng tên | Class loading và danh tính kiểu | So sánh defining class loader của hai đối tượng. |
| Thời gian xử lý thay đổi sau warm-up | JIT | Xem profile, mức biên dịch và thiết kế benchmark. |
| `OutOfMemoryError: Java heap space` | Heap/GC | Xem heap dump, histogram, object retention và tốc độ cấp phát. |
| `OutOfMemoryError: Metaspace` | Class metadata/class loading | Kiểm tra số lớp, class loader và khả năng loader leak. |
| `StackOverflowError` | Java stack | Kiểm tra đệ quy không có điều kiện dừng hoặc chuỗi lời gọi quá sâu. |
| Pause GC dài hoặc dày | GC và allocation | Đọc GC log/JFR, xem heap occupancy, allocation rate và collector. |

Một quy trình điều tra nên kết hợp nhiều loại bằng chứng. Ví dụ, khi nghi ngờ heap leak, GC log cho biết heap có tiếp tục tăng sau các chu kỳ thu gom hay không; histogram hoặc heap dump cho biết loại object nào chiếm chỗ và ai đang giữ reference; JFR có thể cho biết allocation tăng từ luồng xử lý nào. Không nên kết luận chỉ từ mức heap đang dùng khi ứng dụng chưa chạy GC.

## 9. Ghép các thuật ngữ thành một mô hình tư duy

Hãy xét một dịch vụ nhận yêu cầu và tạo đối tượng `Order`:

1. Compiler biến `OrderService.java` thành class file có bytecode. Đây là đầu vào độc lập với CPU.
2. Khi dịch vụ cần `OrderService`, class loader tìm và định nghĩa lớp; JVM xác minh, liên kết và khởi tạo theo yêu cầu.
3. JVM thực thi bytecode bằng interpreter và có thể thu thập profile. Các phương thức nóng có thể được JIT biên dịch thành mã máy.
4. Khi xử lý yêu cầu, chương trình tạo `Order` và các đối tượng liên quan trên heap. Mỗi thread có stack riêng cho frame và biến cục bộ của các lời gọi.
5. Khi xử lý xong, một số đối tượng không còn reachable từ GC roots. GC có thể thu hồi vùng nhớ của chúng trong các chu kỳ sau.
6. Nếu dịch vụ mở file hoặc kết nối, chương trình vẫn phải đóng các tài nguyên đó tường minh; GC không thay thế quy trình đóng tài nguyên.

| Thuật ngữ | Câu hỏi nó trả lời |
|---|---|
| Bytecode | JVM nhận và thực thi định dạng lệnh nào? |
| Class loading | JVM tìm và tạo định nghĩa lớp từ đâu, bằng loader nào? |
| JIT | Đoạn mã nào nên được biên dịch thành mã máy để chạy hiệu quả hơn? |
| Heap | Các object và array được cấp phát, quản lý trong vùng nhớ nào? |
| GC | Những object nào không còn reachable và có thể thu hồi? |

Năm khái niệm này tạo thành nền tảng để học sâu hơn về thực thi bytecode, JIT, mô hình bộ nhớ, garbage collector, luồng và quản lý tài nguyên trong JVM. Khi đọc một sự cố runtime, hãy xác định hiện tượng thuộc bước nào, sau đó chọn đúng bằng chứng: class log cho nạp lớp, bytecode dump cho lệnh, JIT/JFR cho tối ưu và CPU, heap dump cho object retention, GC log cho hoạt động thu gom.
