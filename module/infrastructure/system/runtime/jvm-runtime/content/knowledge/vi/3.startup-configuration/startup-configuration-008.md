# Ergonomics và cách JVM tự chọn cấu hình ban đầu

Khi chạy lệnh `java` mà không chỉ định mọi tham số, JVM vẫn phải quyết định nhiều giá trị để bắt đầu hoạt động: kích thước heap ban đầu và tối đa, bộ thu gom rác (GC), số bộ xử lý mà runtime nhìn thấy, kích thước stack của luồng và một số cấu hình thực thi khác. Cơ chế tự chọn các giá trị này được gọi là **JVM ergonomics**.

Ergonomics giúp ứng dụng chạy được trên nhiều máy và môi trường mà không cần người vận hành đặt từng tham số. Tuy nhiên, giá trị tự chọn phụ thuộc vào phiên bản JDK, nhà cung cấp, hệ điều hành, kiến trúc, tài nguyên máy chủ hoặc container và các tùy chọn khởi chạy. Vì vậy, cần biết JVM đang nhìn thấy tài nguyên nào, các giá trị nào do ergonomics quyết định và cách kiểm tra cấu hình thực tế trước khi tối ưu.

## 1. JVM ergonomics là gì?

**Ergonomics** là cơ chế một JVM implementation dùng để chọn cấu hình mặc định dựa trên môi trường chạy và mục tiêu thiết kế của runtime. Cơ chế này đặc biệt rõ trong HotSpot, nơi JVM có thể tự tính toán một số tham số bộ nhớ, chọn collector mặc định và điều chỉnh cấu hình thực thi.

Ergonomics không phải là một thuật toán bắt buộc trong JVM Specification. Đặc tả quy định hành vi của máy ảo trừu tượng; mỗi implementation được tự quyết định cách chọn các giá trị nội bộ miễn là vẫn tuân thủ các hợp đồng liên quan. Vì vậy, hai JVM có thể chạy cùng bytecode nhưng chọn heap, GC, JIT hoặc cấu hình luồng khác nhau.

Có thể chia quyết định thành ba nhóm:

| Nhóm | Ví dụ | Cách quyết định |
|---|---|---|
| Cấu hình khởi đầu | Initial heap, max heap, collector mặc định | Ước lượng từ tài nguyên và chính sách của runtime khi khởi động. |
| Cấu hình theo nền tảng | Stack mặc định, số luồng compiler, compressed references | Phụ thuộc kiến trúc CPU, hệ điều hành, bản dựng JVM và giới hạn địa chỉ. |
| Điều chỉnh khi chạy | Kích thước vùng heap, lịch GC, mức biên dịch JIT | Runtime quan sát tải và dữ liệu thực thi để điều chỉnh trong phạm vi cho phép. |

Không phải mọi giá trị đều được tự động thay đổi liên tục. Một số giá trị được chọn một lần lúc khởi động; một số collector có thể thay đổi cách sử dụng heap khi ứng dụng chạy; một số tham số vẫn cố định theo giới hạn do người vận hành đặt.

## 2. Những thông tin JVM dùng để chọn cấu hình

Trước khi chọn giá trị, runtime cần biết môi trường thực thi. Các thông tin quan trọng gồm:

- **Bộ nhớ khả dụng:** dung lượng RAM vật lý mà JVM nhận diện, giới hạn bộ nhớ của container hoặc giới hạn do hệ điều hành áp dụng.
- **CPU khả dụng:** số CPU logic, tập CPU được phép chạy, quota CPU và các giới hạn affinity.
- **Kiến trúc và hệ điều hành:** 32-bit hay 64-bit, nền tảng native, giới hạn không gian địa chỉ và đặc điểm hệ thống.
- **Phiên bản và bản dựng JVM:** HotSpot, OpenJ9 hoặc implementation khác; phiên bản JDK và các thay đổi mặc định theo phiên bản.
- **Tùy chọn người vận hành:** `-Xms`, `-Xmx`, cờ `-XX`, system property và tùy chọn được thêm qua biến môi trường hoặc script.
- **Chế độ chạy:** ứng dụng server hay desktop, giới hạn container, mục tiêu throughput hoặc độ trễ do người vận hành cấu hình.

Trong môi trường container, việc nhận diện giới hạn CPU và RAM đặc biệt quan trọng. Nếu JVM chỉ nhìn thấy tài nguyên của máy host thay vì giới hạn container, nó có thể chọn heap hoặc số luồng quá lớn so với tài nguyên mà container thực sự được cấp.

## 3. Ergonomics của heap

### 3.1 Initial heap và maximum heap

Hai tham số thường gặp nhất là:

- `-Xms`: kích thước heap ban đầu, đồng thời đặt mức heap tối thiểu theo cách diễn giải của HotSpot.
- `-Xmx`: kích thước heap tối đa mà JVM được phép sử dụng.

Ví dụ:

```bash
java -Xms256m -Xmx2g -jar service.jar
```

Lệnh này yêu cầu heap bắt đầu ở mức 256 MB và không tăng vượt quá 2 GB. Heap thực tế có thể chưa dùng hết dung lượng đã commit; `-Xmx` là giới hạn tối đa, không phải lượng bộ nhớ ứng dụng luôn sử dụng.

Nếu không chỉ định `-Xms` hoặc `-Xmx`, HotSpot tự chọn giá trị dựa trên lượng RAM mà JVM cho là khả dụng cùng các quy tắc ergonomics của phiên bản đang chạy. Trong nhiều bản HotSpot hiện đại, `MaxRAMPercentage` được dùng để tính giới hạn heap tối đa theo tỷ lệ của lượng RAM được nhận diện. Giá trị mặc định và cách tính có thể thay đổi theo phiên bản, kiến trúc và bản dựng.

### 3.2 Các tham số tỷ lệ bộ nhớ

HotSpot cung cấp một số cờ để điều chỉnh cách tự tính heap:

| Cờ | Vai trò |
|---|---|
| `-XX:InitialRAMPercentage` | Tỷ lệ RAM được dùng làm cơ sở tính heap ban đầu khi không đặt `-Xms`. |
| `-XX:MaxRAMPercentage` | Tỷ lệ RAM được dùng làm cơ sở tính heap tối đa khi không đặt `-Xmx`. |
| `-XX:MinRAMPercentage` | Tham số tỷ lệ dùng trong cách tính heap tối đa cho môi trường có lượng RAM nhỏ theo quy tắc HotSpot; tên cờ dễ gây hiểu nhầm rằng đây là tỷ lệ heap tối thiểu. |
| `-XX:MaxRAM` | Giới hạn lượng RAM mà HotSpot dùng làm cơ sở cho một số phép tính ergonomics. |

Ví dụ minh họa:

```bash
java -XX:MaxRAMPercentage=60.0 -jar service.jar
```

Lệnh này yêu cầu HotSpot dùng tỷ lệ 60% trong phép tính heap tối đa theo lượng RAM mà nó nhận diện. Đây không phải khuyến nghị mặc định cho mọi container. Phần RAM còn lại phải đủ cho Metaspace, code cache, stack của các luồng, direct buffer, GC structures, thư viện native và phần overhead của tiến trình.

Khi đặt `-Xmx` tường minh, giới hạn heap do `-Xmx` chỉ định sẽ chi phối thay cho phép tính tự động theo `MaxRAMPercentage`. Khi đặt `-Xms`, giá trị heap ban đầu cũng được xác định tường minh. Cần kiểm tra toàn bộ tham số và nguồn cấu hình vì script hoặc biến môi trường có thể thêm tùy chọn mà người vận hành không nhìn thấy trong lệnh ngắn ở terminal.

### 3.3 Heap không phải tổng bộ nhớ tiến trình

Một JVM có thể dùng nhiều bộ nhớ ngoài Java heap:

| Thành phần | Nội dung |
|---|---|
| Java heap | Đối tượng và mảng Java. |
| Metaspace | Metadata lớp trong HotSpot. |
| Code cache | Mã máy do JIT biên dịch và dữ liệu liên quan. |
| Thread stacks | Stack native của các luồng Java và luồng nội bộ. |
| Direct/native memory | Direct buffer, JNI allocation, native library và vùng nhớ ngoài heap khác. |
| Runtime/GC overhead | Bảng quản lý, cấu trúc collector, compiler và dữ liệu nội bộ JVM. |

Do đó, đặt `-Xmx` bằng toàn bộ giới hạn bộ nhớ container có thể khiến tiến trình bị hệ điều hành kết thúc vì vượt giới hạn, dù heap chưa đạt `-Xmx`. Cần dành khoảng trống cho bộ nhớ native và số lượng luồng dự kiến. Mức dự phòng phù hợp phải được đo trên ứng dụng và runtime thực tế.

## 4. Container awareness: JVM nhìn thấy tài nguyên nào?

### 4.1 Giới hạn cgroup và tài nguyên của máy host

Container thường chia sẻ kernel với máy host nhưng bị giới hạn bởi cgroup. Ví dụ, một container có thể chạy trên host 32 CPU và 128 GB RAM nhưng chỉ được cấp quota tương đương 2 CPU và giới hạn bộ nhớ 2 GB.

Nếu JVM nhận diện đúng cgroup, ergonomics có thể dựa vào giới hạn container thay vì toàn bộ tài nguyên host. Các bản HotSpot hiện đại trên Linux hỗ trợ container awareness thông qua `UseContainerSupport`; mức hỗ trợ cụ thể phụ thuộc JDK, bản cập nhật và loại cgroup.

Các tham số thường liên quan:

- `-XX:+UseContainerSupport`: bật cơ chế nhận diện giới hạn container trên các bản HotSpot hỗ trợ; ở nhiều bản hiện đại trên Linux đây là mặc định.
- `-XX:-UseContainerSupport`: tắt cơ chế nhận diện container, khiến JVM có thể dựa vào thông tin hệ thống khác.
- `-XX:ActiveProcessorCount=N`: yêu cầu JVM dùng số CPU khả dụng được chỉ định cho một số quyết định ergonomics, bất kể số CPU mà hệ điều hành báo cáo.

Không nên mặc định rằng mọi phiên bản Java đều nhận diện mọi dạng cgroup giống nhau. Khi chạy trên môi trường Kubernetes, Docker hoặc nền tảng container khác, hãy xác minh bằng công cụ của JVM đang triển khai.

### 4.2 CPU request và CPU limit trong container

Trong Kubernetes, CPU request chủ yếu phục vụ lập lịch và phân bổ tài nguyên; CPU limit đặt mức giới hạn sử dụng CPU theo cơ chế của runtime container. JVM thường cần nhận diện quota/cpuset hiệu lực để tính số processor mà nó sử dụng cho ergonomics.

Số processor JVM nhìn thấy có thể ảnh hưởng đến:

- `Runtime.getRuntime().availableProcessors()`.
- Kích thước hoặc mức song song của common ForkJoinPool và một số framework.
- Số luồng GC và compiler.
- Các chính sách nội bộ khác có dựa trên số CPU.

Nếu container bị giới hạn CPU nhưng JVM nhận diện quá nhiều processor, ứng dụng có thể tạo quá nhiều worker hoặc luồng nội bộ, làm tăng tranh chấp CPU và context switching. Nếu số CPU bị nhận diện thấp hơn thực tế, mức song song có thể không tận dụng hết tài nguyên.

### 4.3 Kiểm tra container awareness

Trên HotSpot hỗ trợ, có thể xem thông tin hệ thống và container bằng:

```bash
java -XshowSettings:system -version
```

Để ghi log chi tiết hơn về việc nhận diện container trên Linux HotSpot:

```bash
java -Xlog:os+container=trace -version
```

Nếu JVM không nhận diện đúng giới hạn, hãy kiểm tra phiên bản JDK, cgroup version, quyền đọc các file cgroup và cấu hình runtime container. Có thể dùng `-XX:ActiveProcessorCount` để giới hạn số CPU mà JVM dùng cho ergonomics trong một số tình huống, nhưng cần xác minh tác động tới GC, compiler và framework.

## 5. Ergonomics của Garbage Collector

### 5.1 JVM chọn collector mặc định

Collector mặc định phụ thuộc vào JVM implementation, phiên bản, nền tảng và chế độ build. Với HotSpot, G1 là collector mặc định trên nhiều cấu hình server hiện đại kể từ JDK 9; các bản JDK cũ hơn hoặc nền tảng khác có thể có mặc định khác. Không thể suy ra collector chỉ từ việc ứng dụng dùng Java.

HotSpot có nhiều collector phục vụ các mục tiêu khác nhau, ví dụ:

| Collector | Mục tiêu tổng quát |
|---|---|
| Serial GC | Giảm footprint và độ phức tạp ở ứng dụng nhỏ hoặc môi trường tài nguyên hạn chế; thu gom chủ yếu bằng một luồng. |
| Parallel GC | Ưu tiên throughput bằng cách dùng nhiều luồng cho một số pha GC. |
| G1 GC | Cân bằng throughput và độ trễ, chia heap thành region và điều chỉnh công việc theo mục tiêu pause. |
| ZGC | Hướng đến pause ngắn với các pha concurrent; đặc điểm và khả năng thay đổi theo phiên bản. |
| Shenandoah | Collector concurrent, tập trung giảm thời gian dừng ứng dụng; tính sẵn có tùy bản dựng và nền tảng. |

Bảng này mô tả mục tiêu tổng quát, không phải bảng bảo đảm hiệu năng. Tên collector, khả năng hỗ trợ và mặc định cần được xác nhận với bản JDK đang chạy.

### 5.2 Mục tiêu pause không phải cam kết cứng

Một số collector như G1 cho phép đặt mục tiêu pause bằng tùy chọn như:

```bash
java -XX:MaxGCPauseMillis=200 -jar service.jar
```

Đây là mục tiêu để collector dùng khi lập kế hoạch, không phải cam kết mọi lần GC đều dừng dưới 200 ms. Nếu live set lớn, allocation rate cao hoặc giới hạn heap chặt, collector có thể không đạt mục tiêu.

Tương tự, chọn collector throughput-oriented hoặc low-latency không thể chỉ dựa trên tên ứng dụng. Cần đo pause distribution, throughput, allocation rate, CPU usage và mức tiêu thụ bộ nhớ dưới workload đại diện.

### 5.3 Chỉ định collector tường minh

Nếu cần chỉ định rõ collector trên HotSpot, có thể dùng cờ tương ứng, ví dụ:

```bash
# Chọn Parallel GC
java -XX:+UseParallelGC -jar batch-job.jar

# Chọn G1 GC
java -XX:+UseG1GC -jar service.jar

# Chọn Serial GC
java -XX:+UseSerialGC -jar small-tool.jar
```

Các tùy chọn này thuộc HotSpot và không phải tùy chọn chuẩn cho mọi JVM. Một số collector không có trong mọi bản phân phối hoặc mọi kiến trúc. Khi chỉ định collector tường minh, người vận hành đang thay thế lựa chọn mặc định do ergonomics thực hiện.

## 6. Các lựa chọn ergonomics khác

### 6.1 Compressed Oops

Trên JVM 64-bit, tham chiếu đối tượng có thể cần nhiều bit hơn so với JVM 32-bit. HotSpot có thể bật **Compressed Ordinary Object Pointers (Compressed Oops)** để biểu diễn một số tham chiếu bằng dạng nén, giảm kích thước tham chiếu và có thể tiết kiệm heap/cache memory.

Việc bật cơ chế này phụ thuộc vào heap, object alignment, kiến trúc và quy tắc của HotSpot. Ngưỡng heap không phải một con số bất biến cho mọi cấu hình. Có thể xem cờ `UseCompressedOops` trong kết quả `PrintFlagsFinal`.

Không nên tự bật hoặc tắt cờ này chỉ vì nghĩ rằng tham chiếu nén luôn nhanh hơn. Cần đo footprint và hiệu năng trên đúng workload.

### 6.2 Kích thước stack của luồng

HotSpot chọn kích thước stack mặc định theo nền tảng và bản dựng. `-Xss` cho phép đặt kích thước stack cho mỗi luồng Java, ví dụ:

```bash
java -Xss1m -jar service.jar
```

Stack quá nhỏ có thể gây `StackOverflowError` với call depth lớn hoặc recursion sâu. Stack quá lớn làm tăng mức tiêu thụ bộ nhớ native khi có nhiều luồng. Với hàng trăm hoặc hàng nghìn luồng, tổng ngân sách stack có thể đáng kể.

### 6.3 JIT và số luồng nội bộ

HotSpot có thể chọn chế độ biên dịch và số luồng compiler dựa trên kiến trúc, số CPU và cấu hình VM. Tiered compilation thường kết hợp interpreter với các mức JIT để cân bằng chi phí khởi động và hiệu năng dài hạn.

Khi ứng dụng chạy, profiling giúp runtime xác định phương thức nóng để biên dịch và tối ưu. Những quyết định này khác với việc chọn heap tối đa lúc khởi động: một số được thực hiện hoặc điều chỉnh trong suốt vòng đời ứng dụng.

Không nên giả định mọi phương thức đều được biên dịch ngay khi JVM khởi động. Một ứng dụng ngắn có thể kết thúc trước khi nhiều phương thức trở nên đủ nóng để JIT tối ưu.

## 7. Ergonomics và cấu hình tường minh

Ergonomics cung cấp giá trị mặc định. Người vận hành có thể ghi đè một số lựa chọn bằng tùy chọn khởi chạy. Ví dụ:

```bash
java -Xms512m -Xmx1536m -XX:+UseG1GC -Xss1m -jar service.jar
```

Trong ví dụ này, heap ban đầu, heap tối đa, collector và stack được chỉ định rõ. JVM vẫn có thể tự chọn các giá trị khác chưa được đặt, chẳng hạn số luồng nội bộ, code cache hoặc những tham số phụ thuộc nền tảng.

Khi có xung đột, một số cấu hình có thể khiến JVM báo lỗi ngay lúc khởi động. Ví dụ, `-Xms` lớn hơn `-Xmx` là cấu hình không hợp lệ. Cờ không được hỗ trợ trên runtime hiện tại cũng có thể làm launcher từ chối khởi chạy.

Các tham số có thể đến từ nhiều nguồn:

- Đối số trực tiếp trong lệnh `java`.
- Argument file được nạp qua `@file`.
- Biến môi trường như `JDK_JAVA_OPTIONS` hoặc `JAVA_TOOL_OPTIONS`.
- Script start service, image container hoặc công cụ quản lý tiến trình.

Vì vậy, dòng lệnh được nhìn thấy trong một terminal có thể chưa phản ánh toàn bộ cấu hình của service đang chạy. Cần xem cấu hình tại đúng môi trường triển khai và các tùy chọn JVM thực tế.

## 8. Quan sát các quyết định ergonomics

### 8.1 Xem cờ được chọn lúc khởi động

HotSpot có thể in các cờ được chọn trong quá trình khởi động:

```bash
java -XX:+PrintCommandLineFlags -version
```

Để xem giá trị của các cờ JVM và nguồn/nhóm giá trị mà bản dựng báo cáo:

```bash
java -XX:+PrintFlagsFinal -version
```

Trong kết quả `PrintFlagsFinal`, một số giá trị có thể được đánh dấu là `ergonomic`, `command line` hoặc nhóm khác tùy phiên bản. Điều này giúp phân biệt giá trị do JVM tự chọn với giá trị được đặt tường minh.

Có thể lọc các cờ quan trọng trên PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'InitialHeapSize|MaxHeapSize|InitialRAMPercentage|MaxRAMPercentage|UseG1GC|UseParallelGC|UseSerialGC|UseCompressedOops|ActiveProcessorCount|ThreadStackSize'
```

Tên cờ và cách hiển thị có thể thay đổi theo bản dựng. Hãy kiểm tra bằng chính executable Java của ứng dụng.

### 8.2 Xem cấu hình VM và processor

```bash
java -XshowSettings:vm -version
```

Lệnh này hiển thị một số thông tin VM như heap tối đa theo cách runtime báo cáo. Trong chương trình, có thể xem số processor mà JVM đang sử dụng:

```java
public class ProcessorView {
    public static void main(String[] args) {
        System.out.println(Runtime.getRuntime().availableProcessors());
    }
}
```

Giá trị này là góc nhìn của JVM, có thể khác số CPU vật lý hoặc số CPU của máy host khi chạy trong container.

### 8.3 Kiểm tra một tiến trình đang chạy

Với HotSpot, `jcmd` giúp xem cờ và thông tin VM của tiến trình hiện tại:

```bash
jcmd -l
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
```

`VM.flags -all` cho phép đối chiếu các cờ hiện tại; `VM.info` cung cấp thông tin tổng quát về VM và môi trường. Quyền attach, phiên bản JDK và cấu hình bảo mật có thể giới hạn lệnh chẩn đoán.

## 9. Ví dụ: cùng ứng dụng trên máy phát triển và container

Giả sử ứng dụng chạy trên máy phát triển có nhiều CPU và RAM. Khi đưa vào container, giới hạn thực tế nhỏ hơn nhiều. Nếu JVM nhận diện container đúng, các giá trị ergonomics có thể khác so với lúc chạy trực tiếp trên host.

```text
Máy host
  CPU: nhiều CPU logic
  RAM: bộ nhớ vật lý của máy
       |
       +-- Container ứng dụng
             CPU quota: giới hạn theo cấu hình container
             Memory limit: giới hạn RAM của container
                       |
                       +-- JVM đọc tài nguyên hiệu lực
                             |
                             +-- Tính heap và số processor
                             +-- Khởi tạo GC/JIT/runtime
```

Một cách kiểm tra có hệ thống:

1. Ghi lại `java -version` để xác định JDK và VM implementation.
2. Kiểm tra giới hạn CPU/RAM mà nền tảng container đặt cho tiến trình.
3. Chạy `-XshowSettings:system` và `-XshowSettings:vm` nếu phiên bản hỗ trợ.
4. Dùng `-XX:+PrintCommandLineFlags` và `-XX:+PrintFlagsFinal` để xem các giá trị ergonomics.
5. Kiểm tra `Runtime.availableProcessors()` trong chính ứng dụng.
6. Theo dõi heap, native memory, GC pause, CPU và số luồng dưới tải thực tế.

Nếu cần giới hạn số CPU JVM nhìn thấy, có thể thử `-XX:ActiveProcessorCount=2` trên HotSpot hỗ trợ. Nếu cần kiểm soát heap, có thể dùng `-Xmx` hoặc `MaxRAMPercentage` sau khi đã tính phần bộ nhớ ngoài heap. Đây là các cách kiểm soát có chủ đích; giá trị phù hợp phải được xác nhận bằng số liệu vận hành.

## 10. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| JVM luôn dùng một tỷ lệ RAM cố định cho heap. | Tỷ lệ và cách tính phụ thuộc JDK, JVM, nền tảng, loại môi trường và cờ cấu hình. |
| `-Xmx` là giới hạn tổng bộ nhớ tiến trình. | `-Xmx` chỉ giới hạn Java heap; native memory, stack, metadata và code cache vẫn cần ngân sách. |
| JVM luôn nhìn thấy toàn bộ RAM/CPU của host. | Container-aware JVM có thể dựa trên giới hạn cgroup; mức hỗ trợ phụ thuộc phiên bản và nền tảng. |
| GC mặc định luôn là G1. | Mặc định phụ thuộc phiên bản, bản dựng và nền tảng; phải kiểm tra runtime cụ thể. |
| `MaxGCPauseMillis` bảo đảm mọi pause không vượt con số đã đặt. | Đây là mục tiêu lập kế hoạch, không phải SLA cứng. |
| Cùng JDK version nghĩa là cùng mọi giá trị ergonomics. | Vendor build, kiến trúc, OS, cờ môi trường và giới hạn tài nguyên có thể làm kết quả khác nhau. |
| JVM tự tối ưu mọi thứ nên không cần quan sát. | Ergonomics là điểm khởi đầu; ứng dụng vẫn cần đo, kiểm tra và cấu hình theo workload. |

## 11. Quy trình chọn cấu hình ban đầu cho ứng dụng

Khi triển khai một dịch vụ Java mới, có thể đi theo trình tự sau:

1. **Xác định runtime:** ghi lại vendor, phiên bản JDK, JVM implementation, hệ điều hành và kiến trúc.
2. **Xác định giới hạn thực tế:** RAM, CPU, cgroup/container limit, số luồng dự kiến và giới hạn native memory.
3. **Quan sát mặc định:** xem heap, collector, processor count và các cờ ergonomics trước khi can thiệp.
4. **Đặt mục tiêu vận hành:** throughput, latency, startup time, footprint và mức tải dự kiến.
5. **Chỉ ghi đè những giá trị có lý do:** đặt `-Xms`, `-Xmx`, `MaxRAMPercentage`, collector hoặc `ActiveProcessorCount` khi có bằng chứng cần thiết.
6. **Đo dưới tải đại diện:** kiểm tra GC log, JFR, thread dump, heap/native memory và CPU.
7. **Ghi lại cấu hình hiệu lực:** lưu cờ thực tế và phiên bản runtime để có thể tái tạo kết quả giữa các môi trường.

Không nên sao chép nguyên cấu hình từ một máy phát triển sang container hoặc từ một JDK sang bản dựng khác. Trước tiên cần hiểu JVM đang tự chọn gì và tài nguyên hiệu lực của tiến trình là bao nhiêu.

## 12. Những điểm cần ghi nhớ

- JVM ergonomics là cơ chế runtime tự chọn cấu hình từ tài nguyên, nền tảng, phiên bản và tùy chọn khởi chạy; đây là quyết định triển khai, không phải một thuật toán bắt buộc của JVMS.
- HotSpot có thể tự chọn initial/max heap, collector, số processor, stack và một số tham số thực thi.
- `-Xms` và `-Xmx` đặt heap ban đầu và giới hạn heap tối đa; các tỷ lệ `InitialRAMPercentage` và `MaxRAMPercentage` hỗ trợ tính giá trị khi không đặt trực tiếp.
- Heap chỉ là một phần bộ nhớ tiến trình. Cần dành ngân sách cho Metaspace, code cache, stack, direct/native memory và overhead của JVM.
- Container awareness ảnh hưởng đến cách JVM nhận diện CPU và RAM. Hãy kiểm tra giới hạn cgroup và số processor mà JVM nhìn thấy.
- Collector mặc định, giá trị heap và các lựa chọn ergonomics thay đổi theo JDK, vendor, OS và kiến trúc.
- Dùng `PrintCommandLineFlags`, `PrintFlagsFinal`, `-XshowSettings` và `jcmd` để quan sát cấu hình thực tế trước khi tinh chỉnh.
- Ergonomics là cấu hình khởi đầu hợp lý; quyết định cuối cùng cần dựa trên số liệu GC, JFR, CPU, heap và native memory của workload thực tế.
