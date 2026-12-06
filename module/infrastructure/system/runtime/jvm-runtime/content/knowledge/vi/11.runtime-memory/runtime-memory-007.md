# Code cache và nơi lưu mã máy đã được biên dịch

## Mục tiêu bài học

Khi JVM chạy một ứng dụng Java, mã nguồn đã được biên dịch thành bytecode trong class file. Ban đầu, HotSpot có thể thực thi bytecode bằng interpreter. Những phương thức hoặc vòng lặp được sử dụng thường xuyên có thể được JIT compiler biên dịch thành mã máy để CPU thực thi trực tiếp. Mã máy do JIT tạo ra được lưu trong một vùng bộ nhớ runtime chuyên dụng gọi là **Code Cache**.

Code Cache thường nằm trong native memory của tiến trình JVM. Nó khác với Java heap, nơi chứa phần lớn object của ứng dụng, và khác với Metaspace, nơi lưu metadata lớp. Nếu Code Cache thiếu chỗ, JVM có thể không biên dịch thêm được mã hoặc phải loại bỏ mã biên dịch cũ để thu hồi chỗ. Điều này có thể làm hiệu năng giảm dù Java heap vẫn còn nhiều dung lượng.

Sau bài học, bạn có thể:

- Giải thích bytecode được chuyển thành mã máy và lưu ở Code Cache như thế nào.
- Phân biệt Code Cache, Java heap, Metaspace và bộ nhớ stack của thread.
- Nhận diện `nmethod`, mã OSR, stub và adapter trong Code Cache của HotSpot.
- Hiểu vai trò của C1, C2, tiered compilation và deoptimization.
- Giải thích code cache segmentation, code cache flushing và hiện tượng Code Cache full.
- Theo dõi mức sử dụng Code Cache bằng `jcmd`, unified logging, compilation log và JFR.
- Đánh giá khi nào cần điều chỉnh kích thước Code Cache và cách xác nhận hiệu quả.

## 1. Code Cache nằm ở đâu trong mô hình bộ nhớ JVM?

Java source thường được compiler như `javac` chuyển thành bytecode trong class file. Khi JVM nạp lớp, nó tạo các cấu trúc runtime để biểu diễn lớp và phương thức. Bytecode của phương thức có thể được interpreter thực thi; khi phương thức đủ nóng, JIT compiler có thể tạo mã máy chuyên biệt cho môi trường chạy hiện tại.

Mã máy này cần một vùng nhớ thực thi được. Trên HotSpot, vùng đó là **Code Cache**. CPU không thực thi trực tiếp bytecode JVM; CPU thực thi mã máy native mà interpreter hoặc JIT compiler cung cấp.

```mermaid
flowchart TD
    A["Java source"] --> B["javac"]
    B --> C["Class file: bytecode + metadata"]
    C --> D["Class loading và linking"]
    D --> E["Interpreter thực thi bytecode"]
    E --> F["Hot method / hot loop"]
    F --> G["JIT compiler: C1 / C2"]
    G --> H["Mã máy native"]
    H --> I["Code Cache"]
    I --> J["CPU thực thi mã máy"]
```

JIT compilation diễn ra trong lúc ứng dụng đang chạy. Vì vậy, Code Cache là bộ nhớ runtime thay đổi theo workload: số phương thức nóng, các phiên bản mã biên dịch, OSR entry và mã runtime hỗ trợ có thể làm lượng sử dụng tăng hoặc giảm.

### 1.1. Phân biệt các vùng nhớ

| Vùng nhớ | Chứa gì? | Ví dụ |
|---|---|---|
| Java heap | Object và array của ứng dụng | `new Customer()`, `byte[]`, collection |
| Metaspace | Metadata lớp và cấu trúc liên quan đến class loader trong HotSpot | Thông tin lớp, method metadata, constant pool runtime |
| Code Cache | Mã máy được biên dịch và một số đoạn mã native runtime | JIT-compiled method, OSR nmethod, stub, adapter |
| Java thread stack | Stack frame của từng thread khi gọi phương thức | Local variables, operand stack, return state |
| Native memory khác | Bộ nhớ runtime ngoài heap | Compiler data, thư viện native, thread native stack, direct buffer và cấu trúc JVM |

Code Cache không phải nơi lưu file `.class` hay source `.java`. Bytecode và metadata lớp được quản lý ở các cấu trúc lớp; mã máy native được JIT tạo ra nằm trong Code Cache. Một phương thức có thể đồng thời có bytecode để interpreter dùng và một phiên bản mã máy đã biên dịch để JVM chuyển sang thực thi.

### 1.2. Code Cache là native memory

Code Cache thuộc bộ nhớ của tiến trình JVM, không phải một phần của Java heap. Vì thế:

- Tăng `-Xmx` không trực tiếp tăng dung lượng Code Cache.
- Heap có thể còn nhiều chỗ trong khi Code Cache đã gần đầy.
- Tổng memory của tiến trình còn bao gồm Code Cache và nhiều vùng native khác.
- Dung lượng địa chỉ được reserve không nhất thiết đã được commit hoặc đang chiếm lượng RAM vật lý tương đương.

Khi vận hành JVM trong container, cần tính cả native memory vào giới hạn bộ nhớ tiến trình. Chỉ nhìn heap usage sẽ không giải thích hết RSS hoặc lỗi do giới hạn bộ nhớ của container.

## 2. JIT tạo những gì trong Code Cache?

### 2.1. Interpreter và mã máy đã biên dịch

Interpreter thực thi bytecode theo từng lệnh JVM bằng mã native có sẵn trong runtime. JIT compiler phân tích phương thức hoặc một đoạn vòng lặp, áp dụng tối ưu hóa và tạo mã máy cho đường chạy đó.

JIT có thể tối ưu dựa trên thông tin quan sát được khi chương trình chạy, chẳng hạn:

- Kiểu object thường xuất hiện tại một điểm gọi phương thức.
- Nhánh nào thường được chọn.
- Phương thức nào được gọi thường xuyên.
- Một số phép kiểm tra hoặc lời gọi có thể được inline.

Những giả định tối ưu có thể không còn đúng khi workload thay đổi. JVM có thể deoptimize mã đã biên dịch và quay về interpreter hoặc một phiên bản thực thi ít tối ưu hơn để tiếp tục chạy đúng ngữ nghĩa Java.

### 2.2. Nmethod

Trong HotSpot, một phương thức đã được JIT biên dịch thường được biểu diễn bằng cấu trúc nội bộ gọi là **`nmethod`**. Nmethod gắn với mã máy của phương thức và metadata cần thiết để JVM quản lý nó.

Một nmethod có thể đi kèm:

- Đoạn mã máy thực thi phương thức hoặc một OSR entry.
- Thông tin relocation và dependency cần cho quản lý mã.
- Oop maps để JVM biết vị trí các reference trong register/stack khi cần GC hoặc deoptimization.
- Debug/scope information để tái dựng trạng thái Java khi cần.
- Thông tin exception, safepoint và các điểm chuyển về interpreter.

Nmethod không đơn giản chỉ là một dãy byte. JVM cần metadata để quét reference, xử lý safepoint, deoptimize, invalidation và thu hồi vùng mã khi không còn sử dụng.

### 2.3. Code Cache còn chứa mã runtime hỗ trợ

Code Cache không chỉ chứa các phương thức ứng dụng. HotSpot còn đặt trong đó những đoạn mã native phục vụ runtime, ví dụ:

- Stub xử lý một số thao tác runtime như exception, monitor hoặc barrier.
- Adapter kết nối các quy ước gọi giữa interpreter và mã biên dịch.
- Mã hỗ trợ compiler/runtime và các đoạn mã native đặc biệt khác.

Các đoạn mã không đại diện trực tiếp cho một phương thức Java thông thường thường được gọi chung là non-method code. Vì vậy, khi đọc thống kê Code Cache, hãy phân biệt vùng dành cho nmethod với vùng dành cho non-nmethod code.

## 3. C1, C2 và tiered compilation

HotSpot thường có nhiều mức biên dịch. Trên cấu hình tiered compilation phổ biến, ứng dụng có thể bắt đầu bằng interpreter, sau đó đi qua các mức C1 để thu thập profile và cuối cùng C2 tạo mã tối ưu hơn cho phương thức đủ nóng.

Mô hình khái quát:

| Mức | Cách thực thi/biên dịch | Mục tiêu |
|---|---|---|
| Level 0 | Interpreter | Bắt đầu chạy và thu thập thông tin thực thi |
| Level 1 | C1, ít hoặc không profiling | Biên dịch nhanh với tối ưu cơ bản |
| Level 2 | C1 có profiling hạn chế | Cân bằng tốc độ biên dịch và thu thập profile |
| Level 3 | C1 có profiling đầy đủ hơn | Thu thập thông tin cho tối ưu hóa tiếp theo |
| Level 4 | C2 tối ưu | Tạo mã máy tối ưu hơn cho hot method |

Các level trên là cách mô tả thường gặp trong HotSpot tiered compilation; chi tiết có thể thay đổi theo phiên bản, kiến trúc và cấu hình JVM. Không phải mọi phương thức đều đi qua đủ tất cả level. Một số phương thức có thể chỉ chạy interpreter, được biên dịch ở mức thấp hoặc không bao giờ đủ nóng để lên C2.

### 3.1. Vì sao không biên dịch mọi phương thức ngay từ đầu?

Biên dịch có chi phí CPU và bộ nhớ. Nếu phương thức chỉ được gọi một lần, thời gian JIT biên dịch có thể lớn hơn lợi ích khi thực thi mã máy. JVM cần cân bằng thời gian khởi động, chi phí compiler và hiệu năng dài hạn.

Vì vậy, HotSpot thường biên dịch khi có bằng chứng phương thức hoặc vòng lặp đủ nóng. Code Cache chỉ cần lưu mã máy cho phần chương trình mà JIT thực sự biên dịch, thay vì tạo mã máy cho mọi phương thức trong tất cả class file.

### 3.2. OSR compilation cho vòng lặp đang chạy

Một phương thức có thể đã chạy lâu trong interpreter và đang ở bên trong vòng lặp. JVM không nhất thiết phải chờ lần gọi phương thức tiếp theo mới dùng mã tối ưu. **On-Stack Replacement (OSR)** cho phép JVM biên dịch một entry tương ứng với vị trí đang thực thi trong phương thức, rồi chuyển luồng đang chạy sang mã máy ở một điểm an toàn.

Ví dụ:

```java
public class HotLoop {
    static volatile long sink;

    static long calculate(int seed) {
        long value = seed;
        for (int i = 0; i < 100_000_000; i++) {
            value = value * 1664525L + 1013904223L;
        }
        return value;
    }

    public static void main(String[] args) {
        sink = calculate(args.length + 1);
        System.out.println(sink);
    }
}
```

Vòng lặp dài tạo cơ hội quan sát OSR. Compiler có thể tạo một OSR nmethod cho điểm vào bên trong `calculate`, thay vì chỉ tạo entry thông thường ở đầu phương thức. Ngưỡng kích hoạt và thời điểm biên dịch phụ thuộc JVM, phiên bản và workload; không có số vòng lặp cố định bảo đảm OSR trên mọi máy.

Trong Code Cache, một phương thức có thể có cả phiên bản entry thông thường và phiên bản OSR. Do đó, số nmethod không nhất thiết bằng số phương thức Java duy nhất.

## 4. Code Cache phân vùng trong HotSpot

Trên HotSpot hỗ trợ **segmented code cache**, Code Cache được chia thành các code heap theo loại mã. Cấu trúc phổ biến gồm:

| Code heap | Nội dung |
|---|---|
| `non-nmethods` | Mã native runtime không gắn với phương thức Java thông thường, ví dụ stub và adapter |
| `profiled nmethods` | Nmethod có profiling information, thường liên quan đến các mức biên dịch thu thập profile |
| `non-profiled nmethods` | Nmethod không cần giữ profile theo cách tương tự, thường gồm mã tối ưu hơn |

Việc phân vùng giúp quản lý các loại mã có vòng đời và yêu cầu khác nhau. Mã runtime cần thiết không phải cạnh tranh hoàn toàn với mọi nmethod ứng dụng trong một vùng duy nhất.

Segmented Code Cache được giới thiệu trong HotSpot từ JDK 9. Cấu hình, số vùng và kích thước mỗi vùng phụ thuộc phiên bản và cờ JVM. Khi tiered compilation bị tắt hoặc JVM dùng cấu hình khác, cách bố trí có thể khác; không áp dụng bảng phân vùng này cho mọi JVM implementation.

### 4.1. Tổng dung lượng và dung lượng từng heap

Khi xem Code Cache, hãy đọc cả:

- Kích thước tối đa của từng code heap.
- Dung lượng đã dùng.
- Dung lượng còn trống.
- Mức sử dụng cao nhất nếu công cụ hiển thị.

Một vùng có thể gần đầy trong khi vùng khác còn nhiều chỗ. Vì thế, chỉ nhìn tổng dung lượng trống có thể bỏ qua tình trạng thiếu chỗ ở một phân vùng cụ thể. Ngược lại, số liệu tổng thể giúp đánh giá cấu hình giới hạn của toàn Code Cache.

## 5. Vòng đời của mã đã biên dịch

Mã trong Code Cache không nhất thiết tồn tại mãi sau khi được tạo. Khi giả định tối ưu không còn đúng hoặc phương thức không còn được sử dụng, JVM có thể đánh dấu nmethod không còn phù hợp để gọi mới, chờ các lần thực thi đang chạy kết thúc, rồi thu hồi vùng mã.

Một số trạng thái nội bộ thường gặp trong HotSpot:

- **In use:** mã vẫn hợp lệ và có thể được gọi.
- **Not entrant:** không nhận lời gọi mới, nhưng stack frame đang chạy có thể vẫn còn sử dụng nó.
- **Zombie:** không còn frame đang thực thi; mã có thể được thu hồi khi sweeper xử lý.

Đây là cách mô tả khái quát các trạng thái nmethod trong HotSpot, không phải API Java công khai để ứng dụng điều khiển trực tiếp.

### 5.1. Deoptimization

JIT có thể tạo mã tối ưu dựa trên các giả định được kiểm tra tại runtime. Ví dụ, tại một điểm gọi ảo, profile cho thấy gần như mọi object đều thuộc cùng một implementation. C2 có thể inline phương thức đó và thêm guard kiểm tra kiểu.

Nếu sau này xuất hiện kiểu object khác làm giả định không còn đúng, JVM có thể deoptimize: dừng dùng phiên bản mã tối ưu cho đường gọi mới và chuyển các frame đang chạy về trạng thái có thể tiếp tục bằng interpreter hoặc mã ít tối ưu hơn.

Deoptimization không có nghĩa toàn bộ Code Cache bị xóa. Một nmethod cụ thể có thể bị đánh dấu không entrant, còn nmethod khác vẫn tiếp tục chạy. Việc thu hồi vùng mã diễn ra sau khi không còn frame đang dùng và sweeper xử lý.

### 5.2. Sweeper và code cache flushing

HotSpot có cơ chế quét các nmethod để xác định mã không còn được sử dụng và thu hồi vùng nhớ khi an toàn. Cơ chế này thường được gọi là **code cache sweeping**. Mã cũ có thể được đánh dấu không entrant trước, sau đó mới đủ điều kiện trở thành zombie và được thu hồi.

Code cache flushing là cơ chế cho phép JVM loại bỏ mã biên dịch cũ/ít được sử dụng để tạo chỗ cho mã mới khi cần. Cờ `-XX:+UseCodeCacheFlushing` điều khiển tính năng flushing trong các bản HotSpot hỗ trợ. Giá trị mặc định và hành vi cụ thể phụ thuộc JDK; kiểm tra cờ thực tế thay vì giả định.

Không nên tắt flushing chỉ để giữ mọi nmethod lâu hơn. Khi Code Cache tiến gần giới hạn, việc không thu hồi mã cũ có thể khiến compiler mất khả năng biên dịch thêm phương thức.

## 6. Điều gì xảy ra khi Code Cache đầy?

Khi Code Cache hoặc một phân vùng cần thiết hết chỗ, HotSpot có thể không cấp phát được vùng mã cho lần biên dịch tiếp theo. Tùy phiên bản và trạng thái runtime, JVM có thể:

- Không biên dịch một số phương thức mới.
- Duy trì phương thức ở interpreter hoặc mức biên dịch thấp hơn.
- Thực hiện sweeping/flushing để thu hồi mã cũ nếu cơ chế đó khả dụng.
- Ghi cảnh báo cho biết Code Cache đầy hoặc compiler đã bị tạm dừng/disabled.

Hệ quả thường thấy là throughput giảm hoặc độ trễ tăng do một phần mã nóng không được biên dịch ở mức mong muốn. Ứng dụng vẫn có thể tiếp tục chạy; Code Cache full không đồng nghĩa Java heap đã hết bộ nhớ.

### 6.1. Dấu hiệu cần chú ý

- Log có thông báo `CodeCache is full` hoặc cảnh báo compiler không thể tiếp tục biên dịch.
- Dung lượng `used` gần bằng `max` trong `Compiler.codecache`.
- Số lượng nmethod tăng cao hoặc nhiều lớp/phiên bản được tạo động.
- Số class loader tăng bất thường, ví dụ ứng dụng liên tục tạo proxy hoặc reload plugin.
- Hiệu năng suy giảm sau thời gian chạy dài, dù heap và GC vẫn bình thường.

Không kết luận Code Cache là nguyên nhân chỉ từ một lần đo gần đầy. Hãy kiểm tra log compilation, số liệu code heap theo thời gian, số lượng class loader và workload. Một vùng có mức sử dụng cao nhưng ổn định, không có cảnh báo và hiệu năng tốt có thể là trạng thái bình thường.

### 6.2. Các nguyên nhân có thể làm Code Cache tăng nhanh

- Ứng dụng có nhiều phương thức nóng và workload đa dạng.
- Framework sinh nhiều lớp động, proxy hoặc lambda form khiến nhiều phương thức được biên dịch.
- Plugin/redeploy tạo nhiều class loader và các thế hệ lớp khác nhau.
- Workload thay đổi liên tục khiến JVM biên dịch nhiều phiên bản hoặc OSR entry.
- Các nmethod cũ chưa thể thu hồi vì vẫn còn frame đang thực thi hoặc chưa được sweeper xử lý.
- Cấu hình Code Cache quá nhỏ so với workload và mức biên dịch thực tế.

Class loader leak có thể gián tiếp làm tăng số lớp và số phương thức cần biên dịch, nhưng class loader leak thường tác động rõ đến Metaspace trước. Không đồng nhất Metaspace leak với Code Cache full; cần đo cả hai vùng.

## 7. Cấu hình kích thước Code Cache

Trên HotSpot, các cờ thường dùng gồm:

| Cờ | Ý nghĩa |
|---|---|
| `-XX:ReservedCodeCacheSize=<size>` | Giới hạn dung lượng Code Cache được reserve |
| `-XX:InitialCodeCacheSize=<size>` | Kích thước Code Cache ban đầu |
| `-XX:+UseCodeCacheFlushing` | Bật cơ chế flushing mã cũ khi cần, nếu phiên bản hỗ trợ |
| `-XX:-UseCodeCacheFlushing` | Tắt cơ chế flushing, không khuyến nghị nếu chưa hiểu hệ quả |
| `-XX:+SegmentedCodeCache` / `-XX:-SegmentedCodeCache` | Bật/tắt segmented Code Cache trên các bản HotSpot hỗ trợ |
| `-XX:NonNMethodCodeHeapSize=<size>` | Kích thước vùng non-nmethods trên HotSpot hỗ trợ phân vùng |
| `-XX:ProfiledCodeHeapSize=<size>` | Kích thước vùng profiled nmethods trên HotSpot hỗ trợ phân vùng |
| `-XX:NonProfiledCodeHeapSize=<size>` | Kích thước vùng non-profiled nmethods trên HotSpot hỗ trợ phân vùng |

Ví dụ tăng tổng giới hạn Code Cache:

```bash
java -XX:ReservedCodeCacheSize=256m -jar app.jar
```

Giá trị `256m` chỉ là ví dụ, không phải khuyến nghị chung. Cần chọn theo JDK, kiến trúc, workload, số lượng lớp/phương thức, giới hạn RAM của máy hoặc container và dữ liệu quan sát thực tế.

### 7.1. Không tăng Code Cache theo cảm tính

Trước khi đổi kích thước, hãy xác định:

1. Code Cache đang dùng bao nhiêu và tăng với tốc độ nào?
2. Phân vùng nào đang thiếu chỗ?
3. Có cảnh báo Code Cache full hoặc compiler disabled không?
4. Có nhiều class loader, proxy hoặc generated class bất thường không?
5. Có nmethod cũ được giữ lại do workload dài hoặc deoptimization không?
6. Process/container còn đủ native memory cho Code Cache lớn hơn không?

Tăng `ReservedCodeCacheSize` có thể giảm áp lực cấp phát mã, nhưng cũng làm tăng không gian địa chỉ dành cho Code Cache và có thể tăng lượng native memory được commit theo thời gian. Đừng chỉ tăng giới hạn nếu nguyên nhân gốc là class loader leak, sinh mã không kiểm soát hoặc cấu hình workload bất thường.

## 8. Quan sát Code Cache bằng jcmd

Trên HotSpot, Diagnostic Command `Compiler.codecache` cung cấp thống kê Code Cache của tiến trình đang chạy.

Liệt kê JVM:

```bash
jcmd
```

Xem thống kê:

```bash
jcmd <pid> Compiler.codecache
```

Output thường có thông tin tổng và/hoặc từng code heap, chẳng hạn:

- `size`: kích thước heap code cache.
- `used`: dung lượng đang dùng.
- `max_used`: mức dùng cao nhất được ghi nhận.
- `free`: dung lượng còn trống.
- Số lượng blob hoặc nmethod tùy phiên bản.

Tên cột và cấu trúc output thay đổi theo phiên bản HotSpot. Dùng:

```bash
jcmd <pid> help Compiler.codecache
```

### 8.1. Xem danh sách mã đã biên dịch

Một số bản HotSpot hỗ trợ thêm:

```bash
jcmd <pid> Compiler.codelist
jcmd <pid> Compiler.queue
```

- `Compiler.codelist` có thể liệt kê các phương thức đã được biên dịch.
- `Compiler.queue` cho biết trạng thái hàng đợi biên dịch nếu JVM hỗ trợ lệnh này.

Các lệnh Diagnostic Command không giống nhau trên mọi JVM hoặc phiên bản. Trước khi dùng, hãy kiểm tra:

```bash
jcmd <pid> help
```

Nếu không có lệnh trong danh sách, dùng công cụ tương đương của runtime hoặc dữ liệu JFR/log.

### 8.2. Kiểm tra cờ JVM đang dùng

Để xem cấu hình thực tế:

```bash
jcmd <pid> VM.flags -all
```

Tìm các cờ có tên liên quan đến `CodeCache`, `SegmentedCodeCache`, `ProfiledCodeHeapSize`, `NonProfiledCodeHeapSize`, `NonNMethodCodeHeapSize` và `UseCodeCacheFlushing`. Tên cờ và khả năng thay đổi runtime phụ thuộc JDK; nhiều cờ chỉ có thể đặt khi JVM khởi động.

## 9. Theo dõi JIT compilation và Code Cache bằng log

### 9.1. PrintCompilation

Trên HotSpot, có thể bật log biên dịch:

```bash
java -XX:+PrintCompilation -jar app.jar
```

Log cho biết phương thức nào được biên dịch, level biên dịch và một số trạng thái liên quan. Output có thể bao gồm dấu hiệu OSR hoặc thông tin phương thức được đánh dấu không còn entrant. Định dạng chi tiết phụ thuộc phiên bản.

`PrintCompilation` hữu ích khi cần biết phương thức nóng có được biên dịch hay không. Nó không thay thế thống kê dung lượng Code Cache; hãy kết hợp với `Compiler.codecache`.

### 9.2. Unified logging trên JDK 9 trở lên

HotSpot có unified logging với tag liên quan đến compilation và code cache. Ví dụ:

```bash
java -Xlog:codecache*=debug,compilation=debug -jar app.jar
```

Tag và mức log khả dụng phụ thuộc bản JDK. Nếu runtime từ chối tag hoặc không xuất thông tin cần thiết, xem danh sách hỗ trợ bằng:

```bash
java -Xlog:help
```

Log debug có thể rất lớn và làm tăng I/O. Chỉ bật trong khoảng thời gian điều tra phù hợp, hoặc định tuyến ra file với decorator thời gian để so sánh các mốc.

## 10. Java Flight Recorder cho compilation và deoptimization

JFR giúp ghi lại sự kiện runtime theo thời gian. Tùy JDK và recording configuration, có thể có sự kiện liên quan đến compilation, compiler phase, deoptimization và sweeping. Dùng metadata của chính recording/JDK để xác nhận event nào có sẵn.

Bắt đầu recording cho tiến trình đang chạy:

```bash
jcmd <pid> JFR.start name=codecache-observe settings=profile duration=120s filename=codecache-observe.jfr
```

Đọc tổng quan:

```bash
jfr summary codecache-observe.jfr
jfr metadata codecache-observe.jfr
```

Nếu recording có các event phù hợp, in sự kiện compilation/deoptimization:

```bash
jfr print --events jdk.Compilation,jdk.Deoptimization codecache-observe.jfr
```

Tên event và trường dữ liệu phụ thuộc JDK. Nếu event không có trong recording, kiểm tra `jfr metadata` và recording settings; không kết luận rằng JVM không có hoạt động đó.

JFR có thể giúp trả lời:

- Những phương thức nào được biên dịch trong khoảng thời gian đo?
- Có deoptimization xảy ra không và thời điểm nào?
- Compilation có tăng đột biến cùng lúc với thay đổi workload không?
- Sự kiện compilation có tương quan với GC, thread hoặc latency không?

Để đánh giá Code Cache đã đầy hay chưa, vẫn cần đọc thống kê `Compiler.codecache` và log cảnh báo. JFR không tự thay thế việc đo dung lượng code heap.

## 11. Ví dụ quan sát một phương thức nóng

Tạo file `WarmupDemo.java`:

```java
public class WarmupDemo {
    private static volatile long sink;

    static long transform(long value) {
        long result = value;
        for (int i = 0; i < 200; i++) {
            result = result * 31 + i;
        }
        return result;
    }

    public static void main(String[] args) {
        long total = 0;
        for (int i = 0; i < 5_000_000; i++) {
            total += transform(i + args.length);
        }
        sink = total;
        System.out.println(sink);
    }
}
```

Biên dịch:

```bash
javac WarmupDemo.java
```

Chạy với log compilation:

```bash
java -XX:+PrintCompilation WarmupDemo
```

Nếu muốn quan sát trong lúc tiến trình vẫn chạy, thêm một khoảng chờ cuối chương trình hoặc dùng workload server dài hạn, sau đó lấy PID và chạy:

```bash
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.codelist
```

Chương trình ngắn có thể kết thúc trước khi bạn kịp chạy `jcmd`. Hơn nữa, thời điểm và level biên dịch không được bảo đảm giống nhau giữa các máy; JVM có thể tối ưu biểu thức khác nhau hoặc không biên dịch phương thức theo cách bạn dự đoán. Hãy dùng log để quan sát kết quả thật.

## 12. Phân biệt Code Cache full với các lỗi bộ nhớ khác

| Triệu chứng | Vùng nhớ/nguyên nhân cần kiểm tra |
|---|---|
| `OutOfMemoryError: Java heap space` | Java heap thiếu chỗ hoặc giữ object quá nhiều |
| `OutOfMemoryError: Metaspace` | Metaspace thiếu chỗ; có thể do nhiều lớp hoặc class loader leak |
| Cảnh báo `CodeCache is full` | Code Cache không còn đủ chỗ cho mã mới hoặc phân vùng cần thiết |
| `unable to create native thread` | Thiếu tài nguyên native/thread hoặc giới hạn OS/container |
| RSS tăng nhưng heap ổn định | Native memory, direct buffer, thread stack, Code Cache hoặc thư viện native |

Các triệu chứng có thể xuất hiện cùng nhau. Ví dụ, class loader leak có thể làm Metaspace tăng và đồng thời tăng số phương thức được JIT biên dịch. Hãy thu thập dữ liệu cho từng vùng thay vì gộp tất cả thành “JVM hết RAM”.

## 13. Quy trình điều tra Code Cache gần đầy

Khi nghi ngờ Code Cache gây suy giảm hiệu năng:

1. **Xác nhận runtime.** Ghi phiên bản JDK, JVM implementation, tiered compilation và cờ Code Cache.
2. **Lấy baseline.** Chạy `jcmd <pid> Compiler.codecache` ở nhiều thời điểm, lưu `size`, `used`, `free` và số liệu từng code heap.
3. **Tìm cảnh báo.** Kiểm tra `CodeCache is full`, compiler disabled hoặc log compilation bất thường.
4. **Kiểm tra workload.** Xem số phương thức được biên dịch, OSR, class generation, proxy và số class loader.
5. **Kiểm tra vòng đời mã.** Xem có sweeping/flushing và deoptimization không; tránh giả định nmethod cũ có thể thu hồi ngay khi không còn entrant.
6. **Tương quan thời gian.** Dùng JFR và unified logging để so sánh compilation, deoptimization, GC và latency.
7. **Tìm nguyên nhân gốc.** Nếu lớp/proxy/plugin tăng không giới hạn, điều tra class loader leak hoặc code generation trước khi tăng giới hạn.
8. **Thử điều chỉnh có kiểm soát.** Nếu workload hợp lệ nhưng giới hạn quá thấp, thử tăng `ReservedCodeCacheSize` trên môi trường staging và theo dõi native memory.
9. **Xác nhận.** So sánh Code Cache usage, compilation activity, throughput và latency trước/sau thay đổi.

Không nên tắt JIT hoặc ép mọi phương thức chạy interpreter như cách sửa mặc định. Việc đó có thể làm hiệu năng giảm mạnh. Cũng không nên tắt code cache flushing nếu chưa đo được tác động và hiểu rõ phiên bản JVM.

## 14. Những ngộ nhận cần tránh

- **“Code Cache là một phần của Java heap.”** Trên HotSpot, Code Cache thuộc native memory.
- **“Code Cache chứa bytecode từ file class.”** Nó chủ yếu lưu mã máy đã biên dịch và một số đoạn mã runtime; bytecode được quản lý trong cấu trúc lớp.
- **“Mỗi phương thức chỉ có một nmethod.”** Có thể có nhiều level biên dịch, phiên bản và OSR entry.
- **“JIT biên dịch xong thì mã tồn tại mãi.”** Nmethod có thể bị invalidation, deoptimization, sweeping và thu hồi.
- **“Deoptimization xóa toàn bộ Code Cache.”** Nó tác động đến mã/đường thực thi liên quan, không xóa mọi mã khác.
- **“Heap còn trống thì Code Cache không thể đầy.”** Hai vùng có ngân sách bộ nhớ khác nhau.
- **“Tổng free còn nhiều nghĩa mọi phân vùng đều đủ chỗ.”** Với segmented Code Cache, cần xem từng code heap.
- **“Tăng `-Xmx` giải quyết Code Cache full.”** Cần điều chỉnh Code Cache và native memory riêng.
- **“`System.gc()` giải phóng mã JIT ngay.”** Code cache sweeping và vòng đời nmethod không được điều khiển đơn giản bằng lời gọi GC này.

## Ghi nhớ

HotSpot lưu mã máy do JIT tạo ra trong Code Cache thuộc native memory. Nmethod chứa mã máy cùng metadata phục vụ GC, safepoint và deoptimization; Code Cache còn có stub và adapter. Tiered compilation dùng interpreter, C1 và C2 theo mức độ nóng; OSR cho phép chuyển một vòng lặp đang chạy sang mã máy. Nmethod có thể bị đánh dấu không entrant, được sweeper/flushing thu hồi khi an toàn. Khi Code Cache gần đầy, hãy kiểm tra `Compiler.codecache`, compilation log, class loader và workload trước khi điều chỉnh `ReservedCodeCacheSize`. Luôn phân biệt Code Cache với heap và Metaspace khi chẩn đoán bộ nhớ JVM.
