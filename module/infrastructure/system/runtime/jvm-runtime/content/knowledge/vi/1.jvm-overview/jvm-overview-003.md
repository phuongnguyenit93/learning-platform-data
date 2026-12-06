# Từ mã nguồn, class file đến thực thi trên hệ điều hành

## Mục tiêu bài học

Một chương trình Java bắt đầu từ mã nguồn `.java`, nhưng CPU không trực tiếp thực thi những dòng mã đó. Trình biên dịch chuyển mã nguồn thành bytecode trong các file `.class`; JVM nạp, kiểm tra và thực thi bytecode; còn hệ điều hành quản lý tiến trình, luồng nền tảng, bộ nhớ ảo và các tài nguyên mà tiến trình sử dụng. Trong lúc chạy, JVM có thể biên dịch những đoạn bytecode thường xuyên được thực thi thành mã máy để tăng tốc.

Bài học này đặt các bước đó vào cùng một luồng, từ lúc gõ lệnh `javac` đến khi chương trình kết thúc. Sau bài học, bạn có thể:

- Phân biệt mã nguồn Java, bytecode trong class file và mã máy của CPU.
- Dùng `javac`, `javap` và `java` để biên dịch, quan sát và chạy một chương trình nhỏ.
- Giải thích vai trò của class loader, verifier, linker, bộ thông dịch và JIT compiler.
- Mô tả cách JVM tổ chức vùng nhớ, tạo luồng và sử dụng tài nguyên do hệ điều hành cung cấp.
- Chọn công cụ JVM cơ bản để quan sát quá trình nạp lớp, GC và luồng khi chương trình gặp sự cố.

## 1. Bức tranh tổng thể

Một ứng dụng Java thông thường đi qua chuỗi công việc sau:

```mermaid
flowchart TD
    S["Mã nguồn .java"] -->|"javac"| C["Class file .class"]
    C -->|"java launcher khởi động JVM"| L["Class loading"]
    L --> V["Verification và linking"]
    V --> I["Initialization và gọi main()"]
    I --> X["Interpreter thực thi bytecode"]
    X --> P["Profiling: ghi nhận hành vi chạy"]
    P -->|"mã đủ nóng"| J["JIT compiler tạo mã máy"]
    J --> N["CPU thực thi mã máy"]
    X --> N
    N --> O["JVM tương tác với OS và tài nguyên hệ thống"]
```

Sơ đồ là mô hình khái quát. JVM có thể nạp lớp khi cần, phân giải một số tham chiếu theo cách trì hoãn, và biên dịch mã trong lúc chương trình đang chạy. Không phải mọi phương thức đều được JIT biên dịch; một số đoạn mã có thể tiếp tục được thông dịch trong suốt vòng đời ứng dụng.

Có ba lớp khái niệm cần tách biệt:

| Thành phần | Nó mô tả điều gì? | Ví dụ |
|---|---|---|
| Java language và mã nguồn | Cú pháp, kiểu dữ liệu, lớp, phương thức mà lập trình viên viết | `Hello.java` |
| Java Virtual Machine (JVM) | Máy trừu tượng và quy tắc nạp, kiểm tra, thực thi class file | Bytecode, stack frame, heap, class loader |
| Hệ điều hành và phần cứng | Tiến trình, luồng, bộ nhớ ảo, file descriptor/handle, CPU và thiết bị | Windows, Linux, macOS; CPU x86-64 hoặc ARM64 |

JVM là một đặc tả máy ảo; HotSpot và OpenJ9 là các cách triển khai JVM. Các chi tiết như tên luồng nội bộ, thuật toán JIT hoặc bộ thu gom rác phụ thuộc implementation và cấu hình. Vì thế, khi học mô hình JVM, hãy phân biệt quy tắc được đặc tả với cách một JVM cụ thể hiện thực quy tắc đó.

## 2. Từ mã nguồn Java đến class file

### 2.1. Mã nguồn và trình biên dịch

Lập trình viên viết mã Java trong file `.java`. Trình biên dịch `javac` thuộc JDK phân tích cú pháp, kiểm tra kiểu, giải quyết các tham chiếu mà nó có thể xác định ở thời điểm biên dịch, rồi tạo bytecode trong một hoặc nhiều file `.class`.

Ví dụ, tạo file `src/com/example/HelloRuntime.java`:

```java
package com.example;

public class HelloRuntime {
    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        int result = add(20, 22);
        System.out.println("Result = " + result);
    }
}
```

Biên dịch từ thư mục dự án:

```bash
javac -d out src/com/example/HelloRuntime.java
```

Tùy chọn `-d out` yêu cầu trình biên dịch đặt class file vào thư mục `out`, đồng thời tạo các thư mục package cần thiết. Kết quả là `out/com/example/HelloRuntime.class`.

Một file nguồn không nhất thiết tạo đúng một class file. Lớp lồng nhau, lớp ẩn danh hoặc một số cấu trúc ngôn ngữ có thể sinh thêm class file. Ngược lại, một chương trình có thể được chia thành nhiều file nguồn và phụ thuộc vào nhiều class file hoặc JAR.

### 2.2. Bytecode là gì?

Bytecode là tập lệnh trung gian được định nghĩa cho JVM. Nó không phải mã máy dành riêng cho một CPU. Một class file có thể được dùng trên nhiều hệ điều hành và kiến trúc CPU nếu môi trường có JVM tương thích với phiên bản class file và cung cấp các thư viện cần thiết.

Với phương thức `add`, bytecode thường có dạng tương đương sau:

```text
iload_0      // đẩy tham số int thứ nhất lên operand stack
iload_1      // đẩy tham số int thứ hai lên operand stack
iadd         // cộng hai giá trị int
ireturn      // trả kết quả int về nơi gọi
```

Đây là minh họa cho phần thân phương thức; chỉ số slot và cách trình biên dịch sắp xếp lệnh có thể thay đổi theo mã nguồn. Điểm cần nhận ra là JVM có tập lệnh riêng như `iload`, `iadd`, `invokevirtual`, `invokestatic`, `new` và `return`. Bộ thông dịch của JVM hiểu các lệnh đó, còn JIT có thể chuyển đường chạy thường xuyên thành mã máy.

### 2.3. Cấu trúc class file

Class file có định dạng nhị phân được quy định trong đặc tả JVM. Một số thành phần quan trọng:

| Thành phần | Nội dung |
|---|---|
| Magic number | Bốn byte đầu có giá trị `0xCAFEBABE`, giúp nhận diện class file |
| Phiên bản | Phiên bản định dạng class file, gồm minor và major version |
| Constant pool | Hằng số, tên lớp, tên phương thức, descriptor và các tham chiếu biểu tượng |
| Access flags | Cờ mô tả lớp, phương thức hoặc trường, chẳng hạn `public`, `final`, `static` |
| This class và super class | Lớp hiện tại và lớp cha trực tiếp |
| Interfaces | Các interface mà lớp triển khai |
| Fields và methods | Mô tả trường, phương thức và thuộc tính tương ứng |
| Attributes | Metadata như `Code`, `Exceptions`, `SourceFile`, `LineNumberTable`, `StackMapTable` hoặc `BootstrapMethods` |

Đối với một phương thức có bytecode, thuộc tính `Code` chứa mã lệnh, kích thước tối đa của operand stack, số local variable slot, bảng xử lý ngoại lệ và các thuộc tính phụ. Constant pool giúp bytecode tham chiếu đến lớp, phương thức và hằng số mà không phải nhúng toàn bộ nội dung vào từng lệnh.

Class file là định dạng có cấu trúc, không phải một bản sao văn bản của mã nguồn. JVM có thể chạy class file mà không cần file `.java` gốc. Ngược lại, chỉ có file `.java` thì chưa đủ để JVM chạy theo luồng triển khai thông thường: cần biên dịch trước hoặc dùng một công cụ/runtime có khả năng biên dịch mã nguồn theo cơ chế riêng.

### 2.4. Đọc bytecode bằng javap

`javap` là công cụ trong JDK để xem thông tin class file. Chạy:

```bash
javap -c -p -v -classpath out com.example.HelloRuntime
```

- `-c`: hiển thị bytecode của các phương thức.
- `-p`: hiển thị cả thành viên không public.
- `-v`: hiển thị thông tin chi tiết, bao gồm constant pool và metadata.
- `-classpath out`: chỉ ra nơi chứa class file cần phân tích.

Hãy tìm phần `add` và đối chiếu các lệnh nạp tham số, cộng số nguyên và trả kết quả với mã nguồn. Với `main`, bạn có thể thấy lệnh gọi phương thức `add` và lời gọi API in kết quả. Cách trình biên dịch biểu diễn nối chuỗi có thể khác theo phiên bản Java; ở các phiên bản mới, một số biểu thức nối chuỗi có thể dùng `invokedynamic`.

## 3. Khởi chạy JVM trên hệ điều hành

### 3.1. JDK, runtime và lệnh java

JDK cung cấp các công cụ phát triển như `javac`, `javap`, `jcmd`, `jfr` cùng runtime cần để chạy ứng dụng. Lệnh `java` là launcher: nó nhận tùy chọn runtime, classpath hoặc module path, xác định lớp chính hoặc JAR cần chạy và khởi động JVM.

Chạy ví dụ vừa biên dịch:

```bash
java -cp out com.example.HelloRuntime
```

Kết quả:

```text
Result = 42
```

Classpath `out` cho application class loader biết nơi tìm các lớp của ứng dụng. Thư viện phụ thuộc cũng phải có mặt trong cấu hình chạy. Việc biên dịch thành công không đảm bảo ứng dụng sẽ chạy được nếu JAR cần thiết vắng mặt ở runtime, phiên bản class file không tương thích hoặc module không cho phép truy cập package cần dùng.

### 3.2. JVM nằm ở đâu trong tiến trình OS?

Khi chạy lệnh `java`, hệ điều hành tạo một tiến trình cho chương trình launcher. Trên các triển khai JVM thông dụng, launcher khởi tạo VM thông qua giao diện native trong **cùng tiến trình đó**. Không nên hình dung rằng mỗi lệnh `java` luôn tạo thêm một tiến trình con riêng chỉ để chạy bytecode.

Từ góc nhìn hệ điều hành, đây là một tiến trình có không gian địa chỉ ảo, các luồng thực thi, quyền truy cập và các tài nguyên hệ thống. Bên trong tiến trình, JVM quản lý heap, vùng metadata, code cache, các stack và những cấu trúc runtime khác. JVM cũng gọi mã native của JDK hoặc thư viện hệ thống khi cần tương tác với hệ điều hành.

Quy trình khởi động khái quát:

1. OS tạo tiến trình và nạp executable launcher cùng các thư viện native cần thiết.
2. Launcher đọc tham số, tìm runtime phù hợp và khởi tạo JVM trong tiến trình.
3. JVM chuẩn bị các vùng dữ liệu runtime, cấu trúc quản lý lớp và các luồng ban đầu.
4. JVM nạp lớp chính, kiểm tra và liên kết các lớp cần thiết.
5. JVM thực hiện initialization theo quy tắc Java rồi gọi phương thức `main` của lớp khởi chạy.
6. Ứng dụng tiếp tục tạo đối tượng, gọi phương thức, tạo luồng và sử dụng API trong quá trình chạy.

Các bước nội bộ có thể xen kẽ: JVM không cần nạp tất cả lớp của ứng dụng ngay khi bắt đầu. Nhiều lớp chỉ được nạp khi mã chạy lần đầu cần đến chúng.

## 4. Nạp, kiểm tra, liên kết và khởi tạo lớp

Khi JVM cần sử dụng một lớp, nó phải có định nghĩa lớp tương ứng trong runtime. Công việc này thường được mô tả bằng các giai đoạn loading, linking và initialization.

### 4.1. Loading và class loader

Class loader tìm bytecode từ một nguồn như thư mục, JAR, module hoặc nguồn tùy chỉnh, sau đó yêu cầu JVM định nghĩa lớp. Trong JDK 9 trở lên, ba loader dựng sẵn thường được nhắc đến là:

- **Bootstrap class loader:** nạp các lớp cốt lõi của nền tảng Java, chẳng hạn các lớp thuộc `java.base`.
- **Platform class loader:** nạp các lớp nền tảng Java mà bootstrap loader không định nghĩa.
- **Application (system) class loader:** thường nạp các lớp ứng dụng từ classpath và cấu hình module của ứng dụng.

Mặc định, class loader áp dụng parent-first delegation: hỏi loader cha trước, chỉ tự tìm lớp khi parent không tìm thấy. Ứng dụng server hoặc framework có thể thêm custom loader để cô lập plugin hay phiên bản thư viện. Danh tính một lớp được xác định bởi tên nhị phân **và defining class loader**, vì vậy hai lớp trùng tên do hai loader khác nhau định nghĩa vẫn là hai kiểu khác nhau.

### 4.2. Verification và linking

Sau khi bytecode được nạp, JVM liên kết lớp. Các công việc chính gồm:

- **Verification:** kiểm tra cấu trúc và tính hợp lệ của bytecode, bao gồm các ràng buộc về kiểu và luồng điều khiển để bảo đảm mã tuân theo quy tắc JVM.
- **Preparation:** chuẩn bị cấu trúc lưu trữ cần thiết cho lớp và thiết lập giá trị mặc định cho các trường static theo mô hình JVM.
- **Resolution:** chuyển các tham chiếu biểu tượng trong constant pool thành tham chiếu trực tiếp có thể sử dụng. JVM có thể thực hiện việc này theo cách eager hoặc lazy trong phạm vi đặc tả cho phép.

Verification không chứng minh chương trình không có lỗi logic. Nó kiểm tra bytecode có tuân thủ các ràng buộc của máy ảo hay không; lỗi như chia sai nghiệp vụ, deadlock hoặc truy cập file không hợp lệ vẫn có thể xảy ra khi chạy.

### 4.3. Initialization

Initialization thực thi các bộ khởi tạo tĩnh và phép gán giá trị khởi tạo tường minh cho trường static theo thứ tự được quy định. Một lớp thường được khởi tạo khi có hành động chủ động sử dụng lớp đó, ví dụ tạo instance mới, gọi phương thức static được khai báo trong lớp hoặc đọc/ghi trường static không phải hằng số compile-time theo điều kiện của Java.

Ví dụ:

```java
class RuntimeConfig {
    static final int PORT = readPort();

    static {
        System.out.println("RuntimeConfig initialized");
    }

    private static int readPort() {
        return 8080;
    }
}
```

Thông báo trong static block xuất hiện khi lớp được khởi tạo, không nhất thiết ngay lúc JVM bắt đầu. Nếu khởi tạo thất bại, JVM có thể báo `ExceptionInInitializerError`; những lần sử dụng sau có thể nhận `NoClassDefFoundError` do lớp đã ở trạng thái khởi tạo thất bại.

## 5. Bytecode được thực thi như thế nào?

### 5.1. Interpreter

Interpreter đọc bytecode và thực hiện ngữ nghĩa của từng lệnh bằng mã native của JVM. Cách này cho phép chương trình bắt đầu chạy mà không cần biên dịch toàn bộ ứng dụng thành mã máy trước. Tuy nhiên, việc thông dịch lặp lại một đoạn mã rất thường xuyên có thể tốn chi phí.

### 5.2. JIT compiler và mã máy

JIT (Just-In-Time) compiler biên dịch bytecode thành mã máy trong lúc chương trình đang chạy. JVM thu thập thông tin như số lần gọi phương thức, nhánh thường đi qua và kiểu thực tế xuất hiện. Những đoạn mã đủ “nóng” có thể được biên dịch và tối ưu dựa trên thông tin runtime.

Trong HotSpot, cấu hình tiered compilation thường kết hợp các mức biên dịch có mục tiêu khác nhau: một số mức thu thập profile với chi phí thấp, mức tối ưu cao hơn tập trung vào mã nóng. C1 và C2 là tên các compiler trong HotSpot; đây là chi tiết của implementation, không phải yêu cầu mà mọi JVM đều phải dùng.

JIT có thể thực hiện inline phương thức, loại bỏ kiểm tra dư thừa khi có đủ cơ sở, tối ưu vòng lặp và tạo mã máy phù hợp với CPU hiện tại. Các tối ưu dựa trên giả định runtime có thể bị mất hiệu lực khi hành vi thực tế thay đổi. JVM có thể **deoptimize** và quay về thực thi ở mức ít tối ưu hơn để giữ đúng ngữ nghĩa chương trình.

Điều này giải thích vì sao hiệu năng Java có thể thay đổi theo thời gian:

- Giai đoạn đầu có thể chịu chi phí khởi động, nạp lớp và biên dịch JIT.
- Khi chương trình chạy lâu hơn, profile và mã máy tối ưu có thể giúp tăng throughput hoặc giảm độ trễ.
- Một thay đổi về dữ liệu, kiểu đối tượng hoặc nhánh chạy có thể làm hiệu quả tối ưu thay đổi.

### 5.3. CPU thực thi gì?

CPU thực thi tập lệnh máy của kiến trúc đang chạy, chẳng hạn x86-64 hoặc ARM64. CPU không hiểu trực tiếp bytecode Java. Khi JVM thông dịch, CPU thực thi mã máy của interpreter; khi JIT đã biên dịch một đoạn mã, CPU có thể thực thi trực tiếp đoạn mã máy được sinh ra.

Do đó, tính di động của Java đến từ định dạng bytecode và hợp đồng của JVM/API. Mã máy JIT sinh ra thường phụ thuộc vào kiến trúc CPU, đặc tính runtime và các tối ưu của JVM đang chạy.

## 6. Bộ nhớ runtime và cách JVM sử dụng RAM

Đặc tả JVM định nghĩa các vùng dữ liệu runtime. Một số vùng tồn tại theo từng luồng; một số được chia sẻ giữa các luồng trong cùng JVM.

| Vùng dữ liệu | Phạm vi | Vai trò |
|---|---|---|
| PC register | Mỗi luồng Java | Theo dõi vị trí lệnh đang thực thi của luồng theo mô hình JVM |
| JVM stack | Mỗi luồng Java | Chứa stack frame của các lần gọi phương thức |
| Native method stack | Gắn với việc thực thi phương thức native | Hỗ trợ lời gọi mã native; cách tổ chức phụ thuộc implementation |
| Heap | Chia sẻ trong JVM | Nơi cấp phát đối tượng và mảng; được garbage collector quản lý |
| Method area | Chia sẻ trong JVM theo mô hình đặc tả | Chứa cấu trúc theo lớp, runtime constant pool và dữ liệu liên quan đến phương thức |
| Runtime constant pool | Theo lớp hoặc interface | Lưu hằng số và các tham chiếu biểu tượng phục vụ runtime |

Một lần gọi phương thức tạo một **stack frame** trên JVM stack của luồng gọi. Frame chứa local variables, operand stack và thông tin hỗ trợ liên kết động, trả kết quả. Khi phương thức kết thúc, frame được loại khỏi stack. Đối tượng được tạo bằng `new` thường nằm trên heap; nhiều luồng có thể cùng giữ tham chiếu đến đối tượng đó.

Trong HotSpot, phần metadata lớp thường được quản lý trong **Metaspace**, còn mã máy được biên dịch có thể được lưu trong **Code Cache**. Đây là tên và cách tổ chức của HotSpot, không phải tên vùng bắt buộc trong đặc tả JVM. Không nên đồng nhất Method Area trong đặc tả với một vùng vật lý duy nhất có cùng tên trên mọi JVM.

### 6.1. Heap không phải toàn bộ bộ nhớ tiến trình

Một tiến trình Java có thể sử dụng nhiều bộ nhớ ngoài heap:

- Metaspace và các cấu trúc nội bộ của JVM.
- Code cache chứa mã máy được JIT biên dịch.
- Stack của các luồng nền tảng.
- Direct buffer và các vùng native do thư viện cấp phát.
- Bộ nhớ của thư viện native, runtime và các mapping của hệ điều hành.

Vì vậy, `-Xmx` chỉ đặt giới hạn tối đa cho Java heap; nó không đặt giới hạn tổng RAM mà tiến trình Java có thể dùng. Khi container hoặc máy chủ báo tiến trình vượt giới hạn bộ nhớ dù heap chưa chạm `-Xmx`, cần xem xét cả native memory, số lượng thread, direct buffer và các vùng khác.

### 6.2. Garbage collection

Đối tượng trên heap được thu hồi khi không còn được giữ sống theo quy tắc reachability của JVM. Garbage collector bắt đầu từ các GC roots như tham chiếu đang hoạt động trên stack, tham chiếu static và một số tham chiếu native, rồi xác định đối tượng còn có thể truy cập.

GC quản lý vòng đời bộ nhớ của đối tượng Java; nó không thay thế việc đóng tài nguyên hệ điều hành. File, socket, kết nối cơ sở dữ liệu và lock cần được giải phóng theo API tương ứng. Với tài nguyên hỗ trợ `AutoCloseable`, nên dùng try-with-resources:

```java
try (var input = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of("input.txt"))) {
    System.out.println(input.read());
}
```

Khi block kết thúc, `close()` được gọi tự động. Không nên đợi GC chạy để đóng file hoặc socket.

## 7. JVM, luồng và bộ lập lịch của OS

Java cung cấp mô hình luồng để nhiều công việc có thể tiến triển đồng thời. Với **platform thread**, các JVM thông dụng thường ánh xạ luồng Java vào luồng native do hệ điều hành lập lịch. OS quyết định thời điểm một luồng được cấp CPU; JVM quản lý trạng thái Java, đồng bộ hóa và phối hợp với cơ chế luồng native.

Từ Java 21, **virtual thread** là lựa chọn luồng nhẹ được JVM quản lý. Nhiều virtual thread có thể được lập lịch trên một nhóm nhỏ carrier platform thread. Vì vậy, không nên áp dụng giả định “mỗi Java thread luôn tương ứng một OS thread” cho mọi loại thread hiện đại.

Các điểm giao tiếp giữa JVM và OS gồm:

- Tạo, lập lịch và kết thúc luồng native.
- Cấp phát, ánh xạ và giải phóng vùng nhớ ảo.
- Đọc/ghi file, socket, pipe và thiết bị thông qua API hoặc native code.
- Đồng hồ, tín hiệu, biến môi trường và các dịch vụ hệ thống khác.
- Nạp thư viện native qua cơ chế như JNI.

Khi chương trình bị treo, một thread dump giúp nhìn thấy stack của các luồng Java và trạng thái chờ. Nếu một luồng đang chờ I/O hoặc bị khóa, nguyên nhân có thể nằm ở ứng dụng, JVM, thư viện native hoặc tài nguyên hệ điều hành. Cần đọc stack trace cùng trạng thái thread và bối cảnh hệ thống.

## 8. Một chương trình Java tương tác với OS ra sao?

Hãy xét lệnh đọc file trong ví dụ trên. Mã ứng dụng gọi `Files.newInputStream`; API Java chuyển yêu cầu qua các lớp thư viện của JDK. Việc mở và đọc file cuối cùng cần cơ chế native hoặc system call phù hợp với OS. OS kiểm tra đường dẫn, quyền truy cập và trạng thái file, rồi trả kết quả cho tiến trình. JDK chuyển kết quả đó thành hành vi API Java mà ứng dụng quan sát được.

Một luồng xử lý khái quát:

```mermaid
sequenceDiagram
    participant App as Java application
    participant JDK as Java API / JDK library
    participant JVM as JVM và native runtime
    participant OS as Operating system
    participant Disk as File system / storage
    App->>JDK: Files.newInputStream(path)
    JDK->>JVM: Gọi runtime hoặc native implementation
    JVM->>OS: Yêu cầu mở file
    OS->>Disk: Kiểm tra và mở tài nguyên
    Disk-->>OS: Handle / kết quả
    OS-->>JVM: Trả kết quả hệ thống
    JVM-->>JDK: Chuyển thành kết quả Java
    JDK-->>App: InputStream
```

Chi tiết system call, cách đệm dữ liệu và số lần chuyển qua native phụ thuộc OS, JDK và API cụ thể. Sơ đồ nhằm cho thấy Java API cuối cùng vẫn dựa vào tài nguyên và dịch vụ do hệ điều hành cung cấp.

## 9. Quan sát quá trình chạy bằng công cụ JDK

Khi cần hiểu một chương trình thực sự làm gì, hãy kết hợp công cụ tĩnh và công cụ quan sát runtime:

| Công cụ | Câu hỏi có thể trả lời |
|---|---|
| `javac` | Mã nguồn có biên dịch được và tạo class file ở đâu? |
| `javap -c -v` | Class file chứa bytecode, constant pool và metadata nào? |
| `java -Xlog:class+load=info ...` | Những lớp nào được nạp và nguồn nạp được ghi nhận ra sao trên JDK 9+? |
| `jcmd <pid> VM.version` | Tiến trình đang chạy phiên bản VM nào? |
| `jcmd <pid> Thread.print` | Các luồng đang ở stack nào, có chờ hoặc deadlock không? |
| `jcmd <pid> GC.heap_info` | Heap đang được tổ chức và sử dụng như thế nào? |
| `jcmd <pid> JFR.start name=runtime duration=60s filename=runtime.jfr` | Có thể thu thập một bản ghi Java Flight Recorder trong khoảng thời gian xác định để phân tích hoạt động runtime không? |

`<pid>` là process ID của tiến trình Java cần quan sát. Các lệnh chẩn đoán phải chạy với quyền phù hợp và nhắm đúng tiến trình. Một số lệnh hoặc tùy chọn phụ thuộc phiên bản JDK và JVM implementation; kiểm tra `jcmd <pid> help` hoặc `jcmd <pid> help <command>` khi cần xác nhận cú pháp được hỗ trợ.

Đối với GC log trên JDK 9 trở lên, có thể chạy ứng dụng với:

```bash
java -Xlog:gc* -cp out com.example.HelloRuntime
```

Log giúp quan sát thời điểm GC, loại sự kiện và thay đổi bộ nhớ được ghi nhận. Đừng kết luận ứng dụng thiếu RAM chỉ từ một lần GC; cần xem xu hướng heap sau GC, tần suất và thời gian pause, tốc độ cấp phát cùng giới hạn bộ nhớ của tiến trình.

JFR ghi lại sự kiện runtime như CPU sample, allocation, GC, thread scheduling và một số hoạt động I/O tùy cấu hình. Kết hợp JFR với GC log, thread dump và heap dump giúp chuyển từ triệu chứng bên ngoài sang bằng chứng về nơi JVM đang tiêu tốn thời gian hoặc bộ nhớ.

## 10. Các lỗi thường gặp khi đi qua pipeline

| Triệu chứng | Giai đoạn cần kiểm tra | Hướng điều tra |
|---|---|---|
| `javac: command not found` hoặc không nhận diện lệnh | Môi trường phát triển | Kiểm tra JDK đã cài và `PATH` có trỏ đến thư mục `bin` phù hợp chưa |
| `cannot find symbol` | Biên dịch | Kiểm tra import, tên, kiểu, dependency và classpath/module path lúc biên dịch |
| `ClassNotFoundException` | Loading | Kiểm tra tên lớp và class loader được dùng để tìm lớp |
| `UnsupportedClassVersionError` | Đọc class file | Class file được biên dịch bằng phiên bản mới hơn khả năng hỗ trợ của runtime hiện tại |
| `NoClassDefFoundError` | Linking hoặc sử dụng lớp | Kiểm tra dependency lúc runtime và liệu initialization trước đó có thất bại không |
| `ExceptionInInitializerError` | Initialization | Tìm nguyên nhân gốc trong static initializer hoặc phép gán static |
| `OutOfMemoryError: Java heap space` | Heap | Phân tích heap dump, object retention và tốc độ cấp phát; kiểm tra `-Xmx` trong bối cảnh giới hạn tiến trình |
| `OutOfMemoryError: Metaspace` | Metadata lớp | Kiểm tra số lượng lớp, class loader có thể bị giữ sống và giới hạn Metaspace |
| Tiến trình dùng RAM cao dù heap còn thấp | Native memory và tài nguyên tiến trình | Kiểm tra thread stack, direct buffer, native library, code cache và memory mapping |
| CPU cao hoặc ứng dụng phản hồi chậm | Thực thi và lập lịch | Dùng JFR, CPU profile và thread dump để xác định phương thức nóng, contention hoặc chờ I/O |

Thông báo lỗi thường chỉ ra giai đoạn hoặc loại tài nguyên liên quan, nhưng không tự nó chứng minh nguyên nhân cuối cùng. Ví dụ, `OutOfMemoryError` có nhiều dạng; heap dump hữu ích cho lỗi heap, trong khi native memory tracking hoặc dữ liệu hệ điều hành có thể cần thiết cho vấn đề ngoài heap.

## 11. Thực hành: theo dấu một chương trình từ đầu đến cuối

Thực hiện trên máy đã cài JDK. Tạo file `src/com/example/HelloRuntime.java` bằng mã ở phần 2.

1. Chạy `javac -d out src/com/example/HelloRuntime.java` và xác nhận class file được tạo trong `out/com/example`.
2. Chạy `javap -c -p -v -classpath out com.example.HelloRuntime`. Tìm method `add`, đọc các lệnh bytecode và đối chiếu với hai phép toán trong mã nguồn.
3. Chạy `java -cp out com.example.HelloRuntime`. Ghi lại kết quả và giải thích vì sao lệnh `java` cần tên lớp đầy đủ `com.example.HelloRuntime`.
4. Chạy lại với `-Xlog:class+load=info` trên JDK 9+. Tìm các dòng liên quan đến lớp ứng dụng và lớp thư viện được nạp.
5. Chạy chương trình đủ lâu trong một ứng dụng thử nghiệm có vòng lặp hoặc tác vụ nền, sau đó dùng `jcmd` để xem thread dump và thử thu JFR. So sánh dữ liệu quan sát với sơ đồ runtime.

Khi ghi kết quả, hãy phân loại mỗi quan sát theo một trong ba lớp: thông tin của class file, hành vi bên trong JVM, hay tài nguyên/hoạt động do OS quản lý. Cách phân loại này giúp tránh nhầm bytecode với mã máy hoặc heap với toàn bộ bộ nhớ tiến trình.

## Ghi nhớ

`javac` chuyển mã nguồn thành class file chứa bytecode. Lệnh `java` khởi tạo JVM trong tiến trình do hệ điều hành quản lý. JVM nạp lớp, kiểm tra và liên kết bytecode, khởi tạo lớp rồi thực thi bằng interpreter và có thể JIT biên dịch những đoạn mã nóng thành mã máy. JVM quản lý heap, stack, metadata, GC và các luồng Java; OS quản lý tiến trình, lập lịch luồng nền tảng, bộ nhớ ảo và tài nguyên hệ thống. Khi chẩn đoán vấn đề runtime, hãy xác định lỗi nằm ở khâu biên dịch, class loading, thực thi, vùng nhớ JVM hay tương tác với OS, rồi chọn công cụ phù hợp để thu thập bằng chứng.
