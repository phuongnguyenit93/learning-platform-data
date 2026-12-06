# Hàng đợi biên dịch, luồng compiler và tranh chấp CPU

JVM thường bắt đầu thực thi bytecode bằng interpreter. Khi một method hoặc vòng lặp được gọi đủ thường xuyên, runtime có thể yêu cầu JIT compiler biên dịch nó thành mã máy để tăng tốc. Việc biên dịch thường diễn ra song song với ứng dụng: JVM đưa các compile task vào hàng đợi nội bộ, rồi các compiler thread lấy task và xử lý.

Cơ chế này tạo ra một trade-off. Nếu compiler xử lý nhanh hơn tốc độ phát sinh task, hàng đợi được giữ ngắn và các method nóng sớm có mã tối ưu. Nếu task đến nhanh hơn khả năng xử lý, queue backlog tăng; ứng dụng tiếp tục chạy ở interpreter hoặc tier thấp lâu hơn. Ngược lại, tăng số compiler thread có thể rút ngắn thời gian chờ biên dịch nhưng cũng khiến compiler tranh CPU với các thread phục vụ request.

Muốn điều tra đúng, cần nhìn đồng thời ba yếu tố: **nhu cầu biên dịch**, **năng lực xử lý của compiler thread** và **ngân sách CPU thực tế của tiến trình**. Chỉ thấy CPU cao hoặc queue dài chưa đủ để kết luận phải tăng hay giảm số compiler thread.

## 1. Vì sao JVM cần hàng đợi biên dịch?

Interpreter có thể bắt đầu chạy method nhanh mà không cần đợi JIT. Tuy nhiên, việc diễn giải từng bytecode thường kém hiệu quả hơn mã máy đã được tối ưu cho CPU. JIT compiler biên dịch những method có lợi ích dự kiến cao dựa trên tần suất gọi, vòng lặp nóng và dữ liệu profiling.

Trong lúc ứng dụng chạy, runtime có thể phát hiện:

- Một method được gọi thường xuyên.
- Một vòng lặp có backedge được thực hiện nhiều lần.
- Một method đã được biên dịch ở tier thấp nhưng có đủ profile để tối ưu ở tier cao hơn.
- Một method cần OSR (On-Stack Replacement) để chuyển một lần thực thi đang chạy trong vòng lặp sang mã đã biên dịch.

Thay vì buộc thread ứng dụng tự biên dịch ngay trên đường thực thi trong chế độ mặc định, HotSpot thường tạo compile task và giao cho compiler thread chạy nền. Hàng đợi giúp tách việc phát hiện method nóng khỏi công việc biên dịch tốn CPU.

~~~mermaid
flowchart TD
    A["Ứng dụng chạy bytecode"] --> B["Interpreter / mã đã biên dịch"]
    B --> C["Bộ đếm và profiling ghi nhận độ nóng"]
    C --> D{"Có yêu cầu biên dịch?"}
    D -- "Chưa" --> B
    D -- "Có" --> E["Tạo compile task"]
    E --> F["Hàng đợi biên dịch"]
    F --> G["Compiler thread lấy task"]
    G --> H["C1 hoặc C2 biên dịch"]
    H --> I["Mã máy được cài vào code cache"]
    I --> J["Lời gọi tiếp theo dùng mã đã biên dịch"]
~~~

Đây là mô hình khái quát. Chính sách phát hiện độ nóng, số queue, ưu tiên task và cách cài mã phụ thuộc JVM, compiler mode và phiên bản.

## 2. Tiered compilation: nhiều mức biên dịch

HotSpot thường dùng tiered compilation để cân bằng thời gian khởi động và hiệu năng lâu dài. Interpreter có thể thu thập thông tin thực thi; C1 biên dịch nhanh và có thể chèn profiling; C2 dành nhiều công sức hơn cho tối ưu hóa sâu.

Các level thường gặp trong HotSpot:

| Level | Cách thực thi thường gặp | Mục tiêu |
|---:|---|---|
| 0 | Interpreter | Bắt đầu nhanh, thu thập bộ đếm và profiling |
| 1 | C1, ít hoặc không profiling | Có mã máy nhanh với chi phí biên dịch thấp |
| 2 | C1 với profiling giới hạn | Thu thập một phần thông tin |
| 3 | C1 với profiling đầy đủ | Thu thập dữ liệu phục vụ tối ưu hóa cao hơn |
| 4 | C2 optimizing compiler | Tạo mã máy được tối ưu sâu dựa trên profile |

Các level là cách HotSpot mô tả tiered compilation; chi tiết chính sách và sự hiện diện của từng level phụ thuộc phiên bản, cấu hình và loại compiler.

### 2.1. C1 và C2 có mục tiêu khác nhau

**C1 (client compiler)** thường ưu tiên tốc độ biên dịch và có thể chèn instrumentation để thu thập profile. Nó giúp method có mã máy sớm trong giai đoạn warmup.

**C2 (server optimizing compiler)** thường thực hiện các tối ưu hóa tốn thời gian hơn, tận dụng profile như kiểu receiver thường gặp, nhánh hay được chọn và hành vi gọi method. Mã kết quả có thể nhanh hơn trên hot path, nhưng chi phí biên dịch lớn hơn.

Trong tiered mode, một method có thể được biên dịch nhiều lần qua các tier. Việc thấy cùng method xuất hiện nhiều lần trong log biên dịch không nhất thiết là lỗi; có thể đó là quá trình chuyển từ interpreter sang C1 rồi lên C2.

### 2.2. Profile ảnh hưởng quyết định tối ưu

JIT có thể dùng profile để đưa ra giả định có lợi cho hot path. Ví dụ, nếu một call site thường nhận object thuộc một class cụ thể, compiler có thể tối ưu đường gọi dựa trên quan sát đó. Nếu về sau xuất hiện class khác, giả định có thể không còn đúng và JVM có thể deoptimize để quay lại thực thi an toàn.

Vì vậy, compilation queue không chỉ chứa yêu cầu biên dịch một lần. Nó có thể chứa task cho tier cao hơn, OSR, hoặc biên dịch lại sau khi profile và trạng thái runtime thay đổi.

## 3. Compile task được tạo và đưa vào queue như thế nào?

Trong HotSpot, CompileBroker điều phối việc biên dịch. Khi chính sách runtime quyết định cần biên dịch một method, broker tạo task chứa thông tin method, loại biên dịch và các tham số liên quan. Task được xếp vào queue phù hợp để compiler thread xử lý.

Một compile task có thể mô tả:

- Method cần biên dịch.
- Tier hoặc compiler được yêu cầu.
- Loại task, chẳng hạn biên dịch method thông thường hay OSR.
- Bytecode index (BCI) nếu là OSR.
- Trạng thái và thông tin điều phối khác của runtime.

Các cấu trúc nội bộ như CompileBroker, CompileTask và CompileQueue là chi tiết HotSpot, không phải API Java chuẩn. JVM khác có thể tổ chức hàng đợi và compiler thread theo cách khác.

### 3.1. Queue là vùng chờ, không phải nơi lưu mã máy

Hàng đợi chỉ giữ các yêu cầu đang chờ xử lý. Compiler thread lấy task, thực hiện phân tích và tạo mã máy. Mã máy sau khi biên dịch được cài đặt vào code cache nếu quá trình thành công và runtime còn tài nguyên phù hợp.

Phân biệt:

| Thành phần | Vai trò |
|---|---|
| Compilation queue | Chứa compile task chưa được xử lý |
| Compiler thread | Thực hiện công việc biên dịch |
| Interpreter | Thực thi bytecode khi chưa có mã máy phù hợp |
| Code cache | Lưu mã máy đã biên dịch trong HotSpot |
| Method metadata | Mô tả class và method; không phải queue hoặc mã máy |

Queue dài không có nghĩa code cache đầy. Code cache đầy cũng không đồng nghĩa queue đang backlog. Đây là hai vấn đề riêng, cần kiểm tra bằng dữ liệu khác nhau.

### 3.2. Queue và mức ưu tiên

HotSpot có thể phân loại và ưu tiên task theo compiler, tier, OSR hoặc trạng thái runtime. Một số task quan trọng hơn cho hiệu năng hiện tại có thể được xử lý trước task ít cấp thiết hơn.

Không nên giả định queue hoạt động như FIFO đơn giản hoặc suy ra thứ tự hoàn thành chỉ từ thứ tự method xuất hiện trong log. Chính sách scheduling là chi tiết nội bộ và có thể thay đổi giữa các phiên bản JDK.

## 4. Compiler thread làm gì?

Compiler thread là thread nội bộ của JVM, không phải thread do ứng dụng tạo qua ExecutorService. Trong HotSpot tiered mode, tên thread có thể chứa C1 CompilerThread hoặc C2 CompilerThread; tên cụ thể phụ thuộc phiên bản và cấu hình.

Một compiler thread thường thực hiện các công việc như:

1. Lấy compile task từ queue.
2. Đọc bytecode và metadata liên quan.
3. Phân tích control flow, kiểu dữ liệu và các đường gọi.
4. Sử dụng profile để chọn tối ưu hóa phù hợp.
5. Sinh mã máy và metadata phụ trợ.
6. Cài kết quả vào runtime nếu task vẫn hợp lệ.

Compiler thread tiêu thụ CPU và có thể dùng native memory trong quá trình biên dịch. Những method lớn, control flow phức tạp hoặc tối ưu hóa sâu có thể mất nhiều thời gian hơn method nhỏ.

### 4.1. Compiler thread và application thread cùng dùng CPU

Trong lúc compiler thread biên dịch, application thread vẫn có thể xử lý request, message hoặc tác vụ nền. Cả hai nhóm thread cạnh tranh tài nguyên CPU của cùng tiến trình và cùng container/máy.

Ví dụ khi service vừa khởi động:

- Nhiều request đầu tiên làm method nóng nhanh.
- JVM tạo nhiều compile task.
- C1/C2 compiler thread hoạt động mạnh.
- Application thread cũng cần CPU để xử lý request.
- Nếu CPU quota thấp, thời gian chạy của cả compiler lẫn application thread có thể bị kéo dài.

Sau giai đoạn warmup, compiler queue có thể giảm và application thread được hưởng lợi từ mã máy tối ưu hơn. Tuy nhiên, workload có nhiều class động, method nóng thay đổi liên tục hoặc code cache có vấn đề có thể khiến hoạt động biên dịch tiếp diễn lâu hơn.

## 5. Khi nào queue backlog xuất hiện?

Backlog xảy ra khi tốc độ task được đưa vào queue vượt quá tốc độ compiler thread xử lý trong một khoảng thời gian đủ dài.

Các nguyên nhân thường gặp:

- Nhiều method trở nên nóng gần như đồng thời sau startup hoặc sau khi traffic tăng.
- Nhiều thread chạy các vòng lặp hoặc call path mới, tạo thêm yêu cầu OSR và compilation.
- Compiler thread quá ít so với lượng task và độ phức tạp của method.
- CPU quota hoặc CPU contention làm compiler thread không có đủ thời gian chạy.
- C2 task tốn nhiều thời gian hơn dự kiến do method lớn hoặc tối ưu hóa phức tạp.
- JVM đang xử lý nhiều class, profile hoặc workload thay đổi liên tục.

Queue tăng trong một khoảng ngắn lúc warmup có thể là bình thường. Điều cần quan tâm là queue có duy trì ở mức cao, task chờ lâu, compilation không theo kịp tải và điều đó có tác động đo được tới latency hoặc throughput hay không.

### 5.1. Hậu quả của queue backlog

Nếu method nóng phải chờ biên dịch:

- Method có thể tiếp tục chạy trong interpreter hoặc tier thấp lâu hơn.
- CPU time dành cho interpreter có thể cao hơn.
- Một số hot loop có thể chưa chuyển sang mã OSR tối ưu.
- Throughput giai đoạn warmup có thể thấp hơn kỳ vọng.
- Độ trễ request có thể dao động khi workload liên tục làm nóng các method mới.

Backlog không nhất thiết làm mọi request dừng lại. Trong chế độ background compilation, ứng dụng thường tiếp tục chạy trong khi compiler thread xử lý queue. Trường hợp thread ứng dụng phải chờ compilation có thể xảy ra khi dùng chế độ biên dịch đồng bộ hoặc một số đường xử lý đặc biệt.

## 6. On-Stack Replacement và task cho vòng lặp nóng

Một method có thể chạy lâu trong interpreter, đặc biệt khi chứa vòng lặp lớn. Nếu method chỉ được biên dịch khi lần gọi tiếp theo bắt đầu, vòng lặp hiện tại vẫn phải tiếp tục diễn giải bytecode cho tới khi kết thúc.

**On-Stack Replacement (OSR)** cho phép JVM chuyển một lần thực thi đang ở giữa method sang phiên bản mã máy đã biên dịch tại một điểm phù hợp, thường là vị trí vòng lặp nóng.

Ví dụ:

~~~java
public long calculate(int limit) {
    long sum = 0;

    for (int i = 0; i < limit; i++) {
        sum += transform(i);
    }

    return sum;
}
~~~

Nếu vòng lặp thực hiện nhiều lần, JVM có thể yêu cầu biên dịch OSR cho method tại một BCI trong vòng lặp. Khi task hoàn tất và điều kiện chuyển đổi phù hợp, lần thực thi đang chạy có thể tiếp tục trong mã đã biên dịch.

OSR task cũng cần compiler thread và có thể cạnh tranh với task biên dịch method thông thường. Vì vậy, khi điều tra một workload có vòng lặp dài, cần xem cả compilation thông thường lẫn OSR.

## 7. CPU contention giữa compiler và ứng dụng

CPU contention xảy ra khi nhiều runnable thread cần CPU hơn lượng CPU thực tế được cấp. Compiler thread có thể làm tăng mức sử dụng CPU trong warmup, nhưng không phải cứ thấy compiler thread hoạt động là ứng dụng bị nghẽn.

Một ví dụ trong container có quota tương đương một CPU:

~~~text
CPU quota của container: 1 vCPU

Application threads:
  - nhận request
  - parse dữ liệu
  - gọi dependency
  - serialize response

JIT compiler threads:
  - C1 biên dịch method mới
  - C2 tối ưu hot method
  - OSR biên dịch vòng lặp nóng

Tổng nhu cầu CPU > 1 vCPU
  => các thread phải chia sẻ thời gian CPU
  => request và compilation đều có thể chậm
~~~

Điều quan trọng là so sánh nhu cầu CPU với CPU quota thực tế. Một máy có nhiều core vật lý nhưng container chỉ được cấp một phần CPU sẽ có hành vi khác với chạy JVM trực tiếp trên host.

### 7.1. Dấu hiệu có thể liên quan compiler contention

- CPU tiến trình duy trì gần giới hạn quota trong warmup.
- Thread compiler xuất hiện với mức CPU cao.
- Request latency tăng cùng thời điểm compilation activity tăng.
- Queue compiler tăng trong khi compiler thread có ít thời gian CPU vì bị throttling.
- Sau warmup, compilation giảm và latency/throughput cải thiện.
- Giảm tải hoặc tăng CPU quota làm queue và latency thay đổi.

Đây là các dấu hiệu để hình thành giả thuyết, không phải bằng chứng độc lập. CPU cao cũng có thể đến từ application hot loop, GC, serialization, crypto hoặc native library. Cần kết hợp thread-level CPU, JFR, compilation log và GC log.

## 8. Số lượng compiler thread: quá ít và quá nhiều

HotSpot có cờ CICompilerCount để điều chỉnh số compiler thread trong một số cấu hình. Giá trị mặc định thường do JVM lựa chọn dựa trên số CPU khả dụng, compiler mode và chính sách runtime.

### 8.1. Quá ít compiler thread

Có thể dẫn đến:

- Queue task tăng trong warmup.
- Method nóng chờ lâu trước khi được biên dịch ở tier cao.
- C1/C2 không theo kịp workload tạo task mới.
- Thời gian ở interpreter hoặc tier thấp kéo dài.
- Lợi ích JIT xuất hiện muộn.

Tuy nhiên, nếu CPU quota đã bị application thread sử dụng hết, thêm compiler thread có thể không giúp queue giảm vì tổng CPU vẫn không đổi.

### 8.2. Quá nhiều compiler thread

Có thể dẫn đến:

- Nhiều compiler thread cùng tranh CPU với application thread.
- CPU quota bị tiêu thụ nhanh hơn trong warmup.
- Request latency tăng dù queue giảm.
- Tăng native memory và chi phí quản lý thread.
- Nhiều task cạnh tranh khiến hiệu năng tổng thể không cải thiện.

Tăng số compiler thread chỉ hữu ích nếu compiler thực sự thiếu khả năng xử lý task và hệ thống còn CPU headroom.

### 8.3. Không có một con số tối ưu chung

Cần xem xét:

- Số CPU khả dụng mà JVM nhận diện.
- CPU quota/cpuset của container.
- Số application thread và mức tải.
- Tỷ lệ C1/C2 task và độ phức tạp method.
- Queue length và thời gian chờ.
- Thời gian warmup được chấp nhận.
- Throughput, p95/p99 latency và CPU throttling.

Không nên lấy số compiler thread từ một service khác rồi áp dụng cho mọi JVM. Hai ứng dụng cùng dùng JDK nhưng có workload, số method nóng và CPU quota khác nhau sẽ cần cấu hình khác nhau.

## 9. Các tùy chọn HotSpot liên quan đến compilation

Một số cờ thường gặp:

| Cờ | Tác dụng khái quát |
|---|---|
| CICompilerCount | Điều chỉnh số compiler thread theo hỗ trợ và giới hạn của JVM |
| BackgroundCompilation | Cho phép compilation chạy nền thay vì buộc thread gọi chờ |
| TieredCompilation | Bật/tắt tiered compilation trong HotSpot |
| TieredStopAtLevel | Giới hạn tier cao nhất được sử dụng trong các cấu hình hỗ trợ |
| CompileThreshold | Ngưỡng liên quan invocation counter trong một số chế độ; ý nghĩa phụ thuộc tiered policy |
| PrintCompilation | In thông tin compilation ra output |
| PrintInlining | In thông tin quyết định inline trong các cấu hình diagnostic hỗ trợ |

Kiểm tra cờ của đúng runtime:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Với tiến trình đang chạy:

~~~shell
jcmd <pid> VM.flags -all
~~~

Tên cờ, khả năng thay đổi, giá trị mặc định và trạng thái diagnostic có thể khác giữa JDK vendor/version. Một số cờ chỉ dành cho chẩn đoán hoặc thử nghiệm. Đừng xem mọi cờ trong bảng là khuyến nghị tuning production.

### 9.1. Background compilation và -Xbatch

Trong chế độ background compilation, compiler thread xử lý task song song với ứng dụng. Tùy chọn -Xbatch yêu cầu compilation diễn ra đồng bộ hơn: thread ứng dụng có thể phải chờ công việc biên dịch thay vì tiếp tục chạy trong lúc task được xử lý nền.

Điều này có thể hữu ích trong thử nghiệm để quan sát tác động của compilation hoặc tạo điều kiện đo nhất quán. Nhưng dùng -Xbatch trong production có thể làm tăng thời gian chờ trên đường request và gây startup pause.

Không nên dùng -Xbatch như cách mặc định để “xóa queue”. Nó thay đổi nơi và thời điểm chi phí compilation được trả, không loại bỏ chi phí biên dịch.

### 9.2. Thử nghiệm giới hạn tier

Có thể dùng TieredStopAtLevel trong môi trường thử nghiệm để quan sát sự khác biệt khi JVM dừng ở tier thấp hơn. Ví dụ:

~~~shell
java -XX:TieredStopAtLevel=1 -jar service.jar
~~~

Đây là thí nghiệm so sánh, không phải cấu hình tối ưu mặc định. Giới hạn tier có thể giảm chi phí compiler cao cấp nhưng cũng bỏ mất các tối ưu hóa mà C2 mang lại. Cần đo warmup, steady-state throughput và latency trên cùng workload.

## 10. Đọc compilation log

HotSpot có thể in các sự kiện biên dịch để cho biết method nào được biên dịch, ở tier nào và có phải OSR hay không.

Ví dụ:

~~~shell
java -XX:+PrintCompilation -jar service.jar
~~~

Output minh họa:

~~~text
  128   3       com.example.Parser::parse (72 bytes)
  131   4       com.example.Parser::parse (72 bytes)
  135   4 %     com.example.Parser::scan @ 24 (91 bytes)
~~~

Cách đọc ở mức khái niệm:

- Số đầu là compile id trong log.
- Số tier cho biết level biên dịch trong tiered mode.
- Tên class và method cho biết method được biên dịch.
- Dấu hiệu OSR và BCI có thể xuất hiện trong dòng biên dịch vòng lặp.
- Cùng một method có thể xuất hiện nhiều lần khi chuyển tier hoặc biên dịch lại.

Định dạng chính xác có thể khác giữa phiên bản JDK. Không nên parse output này bằng một regex cố định mà không kiểm tra format của runtime đang dùng.

### 10.1. Unified logging

Trên các bản HotSpot hỗ trợ tag tương ứng, có thể dùng unified logging:

~~~shell
java -Xlog:jit+compilation=debug -jar service.jar
~~~

Để kiểm tra tag và level được hỗ trợ:

~~~shell
java -Xlog:help
~~~

Một số build hoặc phiên bản có thể cung cấp mức chi tiết khác. Bật log debug/trace trong thời gian dài có thể tạo lượng output lớn và ảnh hưởng phép đo; nên giới hạn thời gian, ghi file và kiểm tra overhead.

### 10.2. PrintInlining

Nếu cần hiểu vì sao compiler inline hoặc không inline một method:

~~~shell
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar service.jar
~~~

PrintInlining hữu ích để kiểm tra quyết định tối ưu tại call site. Output có thể rất lớn, vì vậy chỉ bật trong workload nhỏ hoặc thời gian ngắn. Nó không phải bản đồ đầy đủ của mọi quyết định tối ưu trong mọi tier.

## 11. Quan sát queue và compiler thread bằng jcmd

Với HotSpot, một số lệnh chẩn đoán có thể giúp quan sát trạng thái compiler:

~~~shell
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags -all
~~~

- Compiler.queue có thể hiển thị các task đang chờ trong queue nếu lệnh được hỗ trợ trên JDK đó.
- Compiler.codecache cung cấp thông tin về vùng code cache.
- VM.flags -all cho biết các cờ VM và giá trị hiện tại.

Không phải mọi JVM hoặc JDK đều cung cấp cùng tập lệnh. Luôn kiểm tra help của tiến trình trước khi dùng. Chụp nhiều snapshot cách nhau một khoảng ngắn có thể giúp phân biệt queue tăng tạm thời với backlog kéo dài.

### 11.1. Đọc queue snapshot

Một snapshot queue chỉ cho biết trạng thái tại thời điểm lấy mẫu. Khi diễn giải, cần hỏi:

- Queue có task hay không?
- Task thuộc compiler/tier nào?
- Có OSR task hay không?
- Queue có giảm sau một khoảng thời gian không?
- Compiler thread có đang được scheduler cấp CPU không?
- Code cache còn đủ chỗ không?

Một queue rỗng không chứng minh JIT đã hoàn thành mọi tối ưu hóa cần thiết. Có thể chưa có task mới, compiler bị tắt, method không đủ nóng hoặc code cache đã gặp vấn đề. Hãy đối chiếu compilation log và code cache.

## 12. Dùng thread dump và công cụ hệ điều hành

Thread dump có thể cho thấy compiler thread tồn tại và trạng thái của chúng, nhưng thường không đủ để đo chính xác CPU time. Compiler thread là thread nội bộ; stack của chúng có thể chủ yếu nằm trong mã native của JVM.

Lấy thread dump:

~~~shell
jcmd <pid> Thread.print
~~~

Trên hệ thống Linux, có thể xem CPU theo thread:

~~~shell
top -H -p <pid>
pidstat -t -p <pid> 1
~~~

Trên Windows, dùng Task Manager hoặc Resource Monitor để xem CPU của tiến trình; với công cụ chuyên sâu hơn có thể dùng Windows Performance Recorder/Analyzer hoặc Performance Monitor để quan sát thread và CPU scheduling.

Tên compiler thread có thể chứa C1 CompilerThread hoặc C2 CompilerThread trong HotSpot. Nếu thấy compiler thread hoạt động mạnh, cần đối chiếu với CPU quota và application thread. Một thread ở trạng thái RUNNABLE không có nghĩa nó luôn đang chạy trên CPU; nó có thể đang chờ scheduler cấp thời gian.

### 12.1. Phân biệt CPU của compiler và CPU của ứng dụng

Một tiến trình có thể đạt 100% CPU nhưng không biết nhóm thread nào sử dụng phần lớn thời gian. Cần phân tích theo thread:

- Compiler thread dùng CPU cao trong warmup.
- Application worker dùng CPU cao trong xử lý request.
- GC worker dùng CPU cao trong collection.
- Native thread của thư viện hoặc runtime dùng CPU cao.

Nếu compiler thread và application thread đều cần CPU trong container quota thấp, latency có thể tăng dù từng nhóm riêng lẻ không có lỗi. Việc phân loại thread giúp tránh điều chỉnh compiler count khi bottleneck thực ra nằm ở GC hoặc application code.

## 13. Java Flight Recorder cho compilation và CPU

JFR ghi nhận sự kiện runtime theo thời gian, giúp kết nối hoạt động compiler với CPU, thread và latency.

Có thể bắt đầu recording ngắn:

~~~shell
jcmd <pid> JFR.start name=jit-diagnosis settings=profile duration=120s filename=jit-diagnosis.jfr
~~~

Sau khi recording hoàn tất:

~~~shell
jfr summary jit-diagnosis.jfr
jfr metadata jit-diagnosis.jfr
~~~

Metadata giúp xác định event có trong file. Tùy JDK và recording settings, các event liên quan compilation có thể gồm:

- jdk.Compilation
- jdk.CompilerPhase
- jdk.CompilerInlining
- jdk.Deoptimization
- jdk.CodeCacheFull
- jdk.ThreadCPULoad

Có thể in các event hiện có, ví dụ:

~~~shell
jfr print --events jdk.Compilation,jdk.CompilerPhase,jdk.Deoptimization jit-diagnosis.jfr
~~~

Nếu event không tồn tại trong recording hoặc không được bật, hãy kiểm tra metadata và settings của đúng JDK. Không nên giả định mọi profile đều ghi đầy đủ mọi phase compiler hoặc mọi lần inline.

### 13.1. Ghép compilation với CPU và latency

Khi phân tích JFR:

1. Xác định khoảng thời gian compilation event tăng.
2. Xem duration, compiler/tier và method nếu event cung cấp.
3. Đối chiếu thread CPU load và CPU quota của tiến trình.
4. Tìm thời điểm request latency tăng trong cùng khoảng.
5. Kiểm tra event deoptimization hoặc code cache nếu có.
6. Đối chiếu với compilation log và queue snapshot.

JFR compilation event cho biết hoạt động biên dịch; nó không tự chứng minh compilation là nguyên nhân gây latency. Cần xác nhận rằng CPU của compiler cạnh tranh với application thread hoặc queue backlog làm method nóng ở tier thấp lâu hơn.

## 14. Code cache đầy khác với queue backlog

Mã máy do JIT tạo được lưu trong code cache của HotSpot. Nếu code cache chạm giới hạn hoặc gặp tình trạng không thể cấp vùng phù hợp, JVM có thể giảm hoặc ngừng biên dịch thêm, tùy trạng thái và chính sách runtime.

Dấu hiệu có thể gặp:

- Compilation log báo code cache full.
- JFR có event liên quan code cache nếu được ghi.
- Queue không giảm như mong đợi dù compiler thread còn hoạt động.
- Số lượng compiled method hoặc dung lượng code cache gần giới hạn.

Kiểm tra:

~~~shell
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags -all
~~~

Code cache đầy là vấn đề dung lượng và quản lý mã máy; queue backlog là vấn đề task chờ compiler. Hai vấn đề có thể xuất hiện cùng nhau nhưng không đồng nhất.

Không nên tăng code cache hoặc compiler thread chỉ dựa vào CPU cao. Nếu code cache đầy, tăng compiler count không tạo thêm dung lượng lưu mã máy. Nếu queue backlog do CPU quota, tăng code cache cũng không làm compiler xử lý task nhanh hơn.

## 15. Ví dụ điều tra: latency tăng trong warmup

Giả sử một dịch vụ Java chạy trong container với CPU quota thấp. Sau khi deploy, p99 latency tăng trong hai phút đầu rồi ổn định.

Một quy trình điều tra:

**Bước 1 — Ghi lại cấu hình runtime.** Thu JDK vendor/version, tiered compilation, CICompilerCount, CPU quota, heap và collector.

**Bước 2 — Quan sát compilation.** Bật PrintCompilation hoặc unified logging có giới hạn thời gian; xác định số lượng method được biên dịch, tier và OSR.

**Bước 3 — Kiểm tra queue.** Dùng jcmd Compiler.queue nếu JDK hỗ trợ; chụp nhiều snapshot để xem queue có tăng kéo dài hay giảm sau warmup.

**Bước 4 — Xem CPU theo thread.** Dùng công cụ hệ điều hành để xác định compiler thread, application worker hay GC worker đang chiếm CPU.

**Bước 5 — Ghi JFR.** Thu compilation event, thread CPU load và các sự kiện runtime cần thiết trong cùng khoảng thời gian.

**Bước 6 — Đối chiếu latency.** Xác định p95/p99 tăng có trùng compilation burst, CPU throttling hoặc application hot path hay không.

**Bước 7 — Thử nghiệm có kiểm soát.** Nếu có bằng chứng compiler thread tranh CPU, thử giảm compiler count hoặc thay đổi warmup strategy trên staging. Nếu queue backlog là nguyên nhân chính và CPU còn headroom, thử tăng compiler capacity.

**Bước 8 — Đo steady state.** So sánh startup time, warmup duration, throughput, p99 latency, CPU và queue sau thay đổi.

Không nên kết luận chỉ từ việc latency giảm sau khi thay một cờ trong một lần chạy. Cần lặp lại với cùng dữ liệu, tải và cấu hình CPU để tránh nhầm biến động môi trường với tác động của tuning.

## 16. Chiến lược giảm tác động JIT trong production

Có nhiều cách xử lý warmup và compiler contention, nhưng mỗi cách có trade-off:

| Chiến lược | Lợi ích có thể có | Chi phí hoặc rủi ro |
|---|---|---|
| Giữ tiered compilation mặc định | Cân bằng startup và steady-state trên nhiều workload | Vẫn có CPU burst trong warmup |
| Điều chỉnh CICompilerCount | Thay đổi khả năng xử lý compile task | Có thể tăng contention hoặc kéo dài queue |
| Warmup trước khi nhận traffic | Chuyển một phần compilation ra khỏi giai đoạn phục vụ | Cần thời gian và workload warmup đại diện |
| Giới hạn tier trong thử nghiệm | Giảm chi phí biên dịch sâu để so sánh | Mất tối ưu hóa cấp cao |
| Dùng -Xbatch trong thử nghiệm | Dễ quan sát chi phí compilation đồng bộ | Có thể làm thread ứng dụng chờ lâu |
| Giữ CPU headroom khi startup | Giúp compiler và ứng dụng có thêm thời gian CPU | Cần tài nguyên triển khai bổ sung |

### 16.1. Warmup trước khi mở traffic

Một số dịch vụ có thể chạy warmup request hoặc bài tập nội bộ sau khi khởi động, trước khi readiness chuyển sang trạng thái nhận traffic. Mục tiêu là làm nóng các call path quan trọng và cho JIT có thời gian biên dịch trước khi phục vụ tải thật.

Warmup phải đại diện cho workload production. Nếu warmup chỉ chạy một endpoint đơn giản, các method nóng trong luồng nghiệp vụ khác vẫn chưa được biên dịch. Warmup cũng có thể kích hoạt cache, connection pool và dữ liệu nghiệp vụ; cần tránh tạo side effect hoặc tải không cần thiết lên dependency.

### 16.2. Không tối ưu chỉ để queue bằng zero

Queue rỗng không phải mục tiêu vận hành độc lập. Một ứng dụng có ít method nóng có thể có queue rỗng dù đang chạy tốt. Một ứng dụng vừa nhận traffic mới có thể có queue tăng ngắn hạn nhưng vẫn đáp ứng latency.

Mục tiêu nên là:

- Warmup nằm trong ngân sách triển khai.
- Queue không backlog kéo dài gây tác động đo được.
- Compiler không chiếm CPU làm suy giảm request processing.
- Hot method được biên dịch đủ sớm cho workload mục tiêu.
- Steady-state throughput và latency đạt yêu cầu.

## 17. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Compilation queue là queue của ExecutorService | Đây là queue nội bộ JVM/compiler, không phải queue ứng dụng |
| Queue dài luôn có nghĩa CPU compiler quá ít | CPU quota, method phức tạp, task phát sinh nhiều hoặc code cache đều có thể liên quan |
| Tăng compiler thread luôn làm nhanh hơn | Compiler thread có thể tranh CPU với application thread |
| JIT compilation làm ứng dụng dừng hoàn toàn | Background compilation thường cho phép ứng dụng tiếp tục chạy |
| Cùng method xuất hiện nhiều lần là lỗi | Có thể là chuyển tier, OSR hoặc recompilation |
| Queue rỗng nghĩa mọi method đã tối ưu | Có thể chưa có task, method không nóng hoặc compilation bị hạn chế |
| Compiler thread RUNNABLE luôn đang dùng CPU | Thread có thể đang chờ scheduler |
| Code cache đầy và queue backlog là một lỗi | Một bên là dung lượng mã máy, bên kia là task chờ xử lý |
| -Xbatch loại bỏ chi phí biên dịch | Nó thay đổi thời điểm và thread trả chi phí, không loại bỏ compilation |
| CICompilerCount có một giá trị tối ưu cho mọi app | Giá trị phù hợp phụ thuộc CPU, quota, workload và tiered policy |

## 18. Ghi nhớ

- HotSpot thường tạo compile task và đưa vào queue nội bộ để compiler thread xử lý nền.
- Tiered compilation dùng interpreter, C1 và C2 để cân bằng startup, profiling và tối ưu hóa.
- Một method có thể được biên dịch nhiều lần khi chuyển tier hoặc được OSR/recompile.
- Compiler thread là thread nội bộ JVM và tranh CPU với application thread, GC worker cùng các thread khác.
- Queue backlog xảy ra khi task đến nhanh hơn khả năng xử lý; cần phân biệt backlog ngắn lúc warmup với tình trạng kéo dài.
- CICompilerCount có thể điều chỉnh số compiler thread trong HotSpot, nhưng tăng số thread chỉ có ích khi còn CPU headroom.
- -Xbatch làm compilation đồng bộ hơn và có thể khiến application thread chờ; đây chủ yếu là công cụ thử nghiệm/diagnostic.
- PrintCompilation, unified logging, jcmd Compiler.queue, thread-level CPU tools và JFR giúp quan sát compilation.
- Code cache đầy là vấn đề khác với queue backlog.
- Tuning cần đo startup, warmup, steady-state throughput, p95/p99 latency, CPU và GC trên cùng workload.

Khi JIT compilation trùng với CPU spike hoặc latency tăng, hãy ghép queue snapshot, compilation log, compiler-thread CPU và JFR trong cùng khoảng thời gian. Chỉ sau khi xác định được giới hạn nằm ở tốc độ xử lý task hay ngân sách CPU mới nên thay đổi số compiler thread hoặc chiến lược warmup.

