# Thu thập mẫu CPU bằng JFR và công cụ profiler phù hợp

## Mục tiêu

Khi ứng dụng chậm, CPU tăng cao hoặc một số request có độ trễ bất thường, cần xác định thread và đoạn mã đang tiêu thụ thời gian xử lý. Nhìn mức CPU tổng thể chỉ cho biết tiến trình hoặc container đang bận; nó không chỉ ra phương thức nào, loại công việc nào hay nguyên nhân nào tạo ra tải. CPU profiling thu thập các mẫu stack trace trong lúc chương trình chạy, giúp tìm ra những đường gọi chiếm nhiều thời gian CPU.

Java Flight Recorder (JFR) là công cụ ghi sự kiện của JVM, có thể thu thập execution samples, thông tin tải CPU, thread và các sự kiện runtime khác. Khi cần góc nhìn bổ sung, có thể dùng async-profiler, Java Mission Control, VisualVM hoặc công cụ hệ điều hành. Mỗi công cụ có phạm vi quan sát và mức overhead khác nhau.

Sau bài học, người học có thể:

- Phân biệt CPU sampling với wall-clock sampling và thread dump.
- Bắt đầu, kiểm tra, dump và phân tích một bản ghi JFR.
- Đọc execution samples, stack trace và flame graph để tìm hot path.
- Chọn profiler phù hợp khi cần xem Java, native code, allocation hoặc lock contention.
- Đối chiếu kết quả profiler với CPU metrics, thread state và giới hạn CPU của JVM/container.
- Thu thập dữ liệu đủ tin cậy mà vẫn kiểm soát overhead và bảo vệ dữ liệu vận hành.

## 1. CPU sampling cho biết điều gì?

CPU profiler lấy mẫu stack trace của các thread trong một khoảng thời gian. Mỗi mẫu thể hiện đường gọi đang được thực thi tại thời điểm lấy mẫu. Khi một phương thức xuất hiện trong nhiều mẫu, phương thức đó có khả năng đang chiếm phần đáng kể thời gian CPU của workload được ghi nhận.

Ví dụ, trong 30 giây profiler thu được nhiều mẫu có stack:

~~~text
RequestHandler.handle
  OrderService.calculate
    PricingEngine.reprice
      BigDecimal.multiply
~~~

Nếu stack này chiếm tỷ lệ lớn trong các mẫu CPU, việc tính toán giá có thể là hot path. Điều đó chưa tự chứng minh BigDecimal.multiply là nguyên nhân duy nhất; cần xem cả caller, dữ liệu đầu vào, số lần gọi và các stack khác.

### CPU time và wall-clock time

Hai khái niệm này cần được phân biệt:

- **CPU time** là thời gian thread thực sự được CPU thực thi.
- **Wall-clock time** là thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc, bao gồm cả thời gian chờ I/O, lock, scheduler hoặc tài nguyên khác.

CPU sampling tập trung vào mã đang chạy. Wall-clock sampling có thể ghi nhận stack của thread trong cả thời gian chờ, tùy profiler và chế độ lấy mẫu. Vì vậy:

| Quan sát | Diễn giải có thể có |
| --- | --- |
| CPU cao, CPU samples tập trung ở một số method | Công việc tính toán đang chiếm CPU |
| Wall time cao, CPU thấp, nhiều thread chờ socket | Có thể bị giới hạn bởi I/O hoặc dịch vụ phụ thuộc |
| Wall time cao, CPU thấp, nhiều thread chờ monitor/lock | Có thể có lock contention |
| CPU cao ở nhiều thread cùng một method | Có thể là tải tính toán song song hoặc một điểm nóng dùng chung |
| CPU process thấp nhưng request chậm | Kiểm tra queue, giới hạn concurrency, network, lock và downstream |

Một thread ở trạng thái RUNNABLE không nhất thiết liên tục được CPU thực thi. Trạng thái thread và CPU sample cần được đối chiếu với nhau.

### Sampling là phép ước lượng thống kê

Profiler không đo chính xác mọi lệnh máy hoặc mọi lần gọi method. Nó lấy mẫu theo chu kỳ hoặc theo cơ chế của công cụ. Kết quả là ước lượng tỷ lệ thời gian, không phải số đo tuyệt đối cho từng lời gọi.

Các giới hạn cần nhớ:

- Một method rất ngắn có thể không xuất hiện trong mẫu dù được gọi nhiều lần.
- Một đoạn xử lý ngắn nhưng chạy liên tục có thể chiếm nhiều mẫu.
- Workload quá ngắn hoặc số mẫu quá ít khiến tỷ lệ dao động mạnh.
- JIT có thể inline method, khiến stack trace thể hiện đường gọi khác với source code ban đầu.
- Mã native, framework và thư viện có thể cần symbol phù hợp để đọc stack rõ ràng.
- Một lần capture không đại diện cho mọi kích thước payload, thời điểm tải hoặc trạng thái hệ thống.

Hãy thu thập trong khoảng thời gian có workload đại diện, lặp lại phép đo khi cần và dùng metric tổng thể để kiểm tra tính nhất quán.

## 2. JFR và các sự kiện CPU

JFR là bộ ghi sự kiện tích hợp trong nhiều bản phân phối JDK hiện đại. Nó thu thập dữ liệu runtime với overhead thường thấp khi dùng cấu hình phù hợp. JFR có thể ghi sự kiện trong một khoảng thời gian ngắn hoặc chạy dạng recording liên tục có giới hạn dung lượng.

Các sự kiện hữu ích khi chẩn đoán CPU gồm:

| Sự kiện | Thông tin |
| --- | --- |
| jdk.ExecutionSample | Mẫu stack của thread Java đang thực thi |
| jdk.CPULoad | Tải CPU của JVM process và máy tại thời điểm ghi |
| jdk.ThreadCPULoad | Thông tin CPU theo thread, nếu JDK/cấu hình cung cấp |
| jdk.NativeMethodSample | Mẫu thực thi trong native method, nếu được hỗ trợ và bật |
| jdk.JavaMonitorEnter | Thời gian chờ để vào monitor đã bị tranh chấp |
| jdk.ThreadPark | Sự kiện thread park, thường liên quan đến chờ đồng bộ hoặc cơ chế điều phối |

Tên sự kiện và mức độ chi tiết có thể khác giữa các phiên bản JDK và cấu hình recording. Hãy kiểm tra danh sách sự kiện thực tế trong bản ghi thay vì giả định mọi event đều được bật.

jdk.ExecutionSample là dữ liệu trọng tâm để tìm hot method. jdk.CPULoad giúp đặt mẫu vào bối cảnh tải của process và máy. Các sự kiện monitor/park hỗ trợ điều tra chờ và tranh chấp; chúng không thay thế CPU profile.

## 3. Bắt đầu recording bằng jcmd

Trước tiên xác định PID của JVM cần quan sát. Trên máy có JDK tương thích và quyền truy cập tiến trình:

~~~bash
jcmd -l
~~~

Lệnh liệt kê các JVM mà công cụ có thể nhìn thấy. Nếu ứng dụng chạy trong container, thực hiện từ môi trường có thể attach tới JVM đó; thường cần chạy công cụ bên trong cùng container hoặc cùng namespace và dưới user phù hợp.

### Ghi CPU trong một khoảng thời gian

Ví dụ bắt đầu recording trong 60 giây với cấu hình profile:

~~~bash
jcmd <pid> JFR.start name=CpuCapture settings=profile duration=60s filename=cpu-capture.jfr
~~~

Thay <pid> bằng PID thực tế. Chọn thư mục đích có quyền ghi và đủ dung lượng. Trên Windows, có thể dùng đường dẫn tuyệt đối phù hợp với máy, ví dụ C:\temp\cpu-capture.jfr; tránh đường dẫn có khoảng trắng nếu chưa xử lý quoting theo cú pháp jcmd.

Cấu hình profile thường bật nhiều thông tin hơn cấu hình mặc định, phù hợp cho một phiên profiling ngắn. Nó có thể tạo overhead và file lớn hơn. Không nên dùng cấu hình chi tiết nhất trong thời gian dài nếu chưa đánh giá tác động.

Kiểm tra trạng thái recording:

~~~bash
jcmd <pid> JFR.check
~~~

Nếu muốn dừng sớm và ghi file:

~~~bash
jcmd <pid> JFR.dump name=CpuCapture filename=cpu-capture.jfr
jcmd <pid> JFR.stop name=CpuCapture
~~~

Nếu đã chỉ định duration và filename khi start, recording sẽ tự kết thúc theo thời hạn và ghi file. Không cần dump lần nữa trừ khi muốn lấy bản ghi trước thời điểm kết thúc.

### Ghi liên tục có giới hạn

Với tình huống khó tái hiện, có thể dùng recording dạng disk với giới hạn tuổi và dung lượng, sau đó dump khi sự cố xuất hiện:

~~~bash
jcmd <pid> JFR.start name=ContinuousCpu settings=profile disk=true maxage=10m maxsize=250m
~~~

Khi cần lưu phần dữ liệu đã ghi:

~~~bash
jcmd <pid> JFR.dump name=ContinuousCpu filename=cpu-window.jfr
~~~

Sau khi hoàn tất điều tra:

~~~bash
jcmd <pid> JFR.stop name=ContinuousCpu
~~~

Giá trị maxage và maxsize ở trên chỉ là ví dụ. Chọn giới hạn phù hợp với lưu lượng, dung lượng đĩa và chính sách lưu trữ. Recording liên tục cần được quản lý như một nguồn dữ liệu vận hành, không để file tăng không giới hạn.

### Nếu không attach được

Các nguyên nhân thường gặp:

- PID không thuộc JVM mà công cụ nhìn thấy.
- Công cụ jcmd không tương thích hoặc không thuộc JDK phù hợp.
- User hiện tại không có quyền attach tới process.
- JVM chạy trong container hoặc namespace khác.
- Attach mechanism bị vô hiệu hóa hoặc bị giới hạn bởi môi trường.

Không tự ý thay đổi quyền của process hoặc cấu hình bảo mật trên hệ thống dùng chung. Hãy kiểm tra cách triển khai, dùng công cụ trong đúng container hoặc cấu hình recording từ lúc khởi động nếu attach không được phép.

## 4. Mở và đọc bản ghi JFR

### Java Mission Control

Java Mission Control (JMC) là công cụ đồ họa để mở file .jfr. Khi phân tích, nên bắt đầu từ tổng quan rồi đi sâu vào stack:

1. Mở recording và xem thời gian bắt đầu, thời lượng, JDK và thông tin môi trường.
2. Kiểm tra CPU load của JVM process và máy.
3. Mở phần Method Profiling hoặc trang hiển thị execution samples để tìm stack xuất hiện nhiều.
4. Lọc theo thread, package hoặc khoảng thời gian nếu cần.
5. Đối chiếu với thread activity, monitor enter, thread park và allocation.
6. Chọn một hot stack rồi lần theo caller về endpoint hoặc tác vụ tạo ra nó.

Tên tab và bố cục có thể khác giữa các phiên bản JMC. Nếu recording không có event mong muốn, kiểm tra cấu hình sự kiện và phiên bản JDK đã tạo file.

### Công cụ dòng lệnh jfr

JDK có công cụ jfr để xem tóm tắt và in sự kiện:

~~~bash
jfr summary cpu-capture.jfr
~~~

Lệnh này cho biết khoảng thời gian, phiên bản và số lượng event trong file. Kiểm tra riêng execution samples và CPU load:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.CPULoad cpu-capture.jfr
~~~

Nếu muốn xem một loại event cụ thể, có thể chỉ định riêng tên event:

~~~bash
jfr print --events jdk.ExecutionSample cpu-capture.jfr
~~~

Output có thể dài. Hãy giới hạn khoảng thời gian hoặc lọc kết quả bằng công cụ phân tích phù hợp thay vì cố đọc toàn bộ recording trong terminal.

JFR command-line tool có các tùy chọn khác nhau theo JDK. Nếu một tùy chọn không được hỗ trợ, xem jfr help trên đúng JDK đang dùng.

## 5. Đọc execution samples và flame graph

Execution samples thường được tổng hợp theo stack trace. Một stack xuất hiện nhiều lần cho thấy nhiều mẫu được ghi nhận khi thread đang ở đường gọi đó.

### Self time và total time

- **Self time** là phần mẫu gắn trực tiếp với method đang xét.
- **Total time** hoặc **inclusive time** tính cả mẫu ở các method con được gọi bên dưới.

Một method cha có total time cao có thể chỉ là nơi gọi một method con đắt đỏ. Hãy so sánh self time và total time để biết chi phí nằm ở chính method hay ở các lời gọi bên dưới.

Ví dụ:

~~~text
OrderController.handle          total 72%
  OrderService.calculate        total 68%
    PricingEngine.reprice       self 55%
    TaxService.calculate        self 8%
~~~

Trong ví dụ giả định, PricingEngine.reprice là ứng viên đáng xem xét vì self time lớn. Tối ưu controller mà không thay đổi phần tính toán này có thể không làm giảm đáng kể CPU.

### Cách đọc flame graph

Flame graph biểu diễn stack trace dưới dạng các khối:

- Trục ngang biểu diễn tỷ lệ mẫu hoặc trọng số được tổng hợp; khối rộng hơn thường chiếm nhiều mẫu hơn.
- Trục dọc biểu diễn các frame trong stack; frame phía trên được gọi từ frame bên dưới theo cách hiển thị của flame graph.
- Các khối cùng chiều ngang có quan hệ stack; vị trí ngang không phải timeline.
- Màu thường dùng để phân biệt hoặc hỗ trợ đọc, không nhất thiết biểu diễn mức CPU nếu công cụ không định nghĩa như vậy.

Khi xem flame graph:

1. Tìm các khối rộng ở tầng sâu để nhận diện method có self samples đáng kể.
2. Lần xuống các frame cha để hiểu request hoặc task nào gọi method đó.
3. Kiểm tra nhiều nhánh rộng thay vì chỉ tập trung vào khối lớn nhất.
4. Đối chiếu với payload size, thread name và khoảng thời gian.
5. Sau khi thay đổi, capture lại trong workload tương đương để xác nhận kết quả.

Một flame graph CPU không cho biết trực tiếp request nào chậm nhất nếu recording không gắn được stack với request context. Cần thêm trace hoặc metric theo endpoint để nối hot path với hành vi nghiệp vụ.

## 6. Dùng async-profiler khi cần góc nhìn bổ sung

async-profiler là profiler lấy mẫu có thể quan sát Java và, trong môi trường hỗ trợ, cả native stack. Công cụ này hữu ích khi cần flame graph CPU, wall-clock, allocation hoặc lock contention.

Ví dụ với giao diện dòng lệnh asprof:

~~~bash
asprof -e cpu -d 30 -f cpu-flamegraph.html <pid>
~~~

Lệnh trên lấy mẫu CPU trong 30 giây và xuất flame graph HTML. Một số bản phát hành cũ dùng script profiler.sh thay cho asprof; cú pháp và tùy chọn có thể khác theo phiên bản đã cài.

Các event thường dùng:

| Event | Mục đích |
| --- | --- |
| cpu | Tìm code path tiêu thụ CPU |
| wall | Tìm nơi thread tiêu tốn wall-clock time, kể cả khi chờ |
| alloc | Tìm nơi cấp phát object hoặc bộ nhớ |
| lock | Tìm các điểm liên quan đến lock contention |

Không phải event hoặc chế độ nào cũng được hỗ trợ giống nhau trên mọi hệ điều hành và phiên bản. Kiểm tra asprof --help và tài liệu của bản cài đặt.

### Khi nào dùng CPU, wall, alloc hoặc lock?

- Dùng **cpu** khi process bận và cần tìm code path tiêu thụ CPU.
- Dùng **wall** khi request chậm nhưng CPU không cao, hoặc nghi ngờ thread chờ I/O/lock.
- Dùng **alloc** khi allocation rate cao, GC thường xuyên hoặc heap tăng nhanh.
- Dùng **lock** khi có dấu hiệu nhiều thread tranh chấp monitor hoặc khóa.

Một profile wall rộng ở method chờ không có nghĩa method đó tốn CPU. Nó cho biết thời gian trôi qua trong đường gọi đó; cần đọc loại profile trước khi kết luận.

async-profiler có thể cần quyền hệ điều hành hoặc khả năng truy cập perf events để thu thập native stack. Trong container, quyền và kernel configuration có thể giới hạn profiler. Chỉ cấp capability cần thiết theo quy trình vận hành; không bật quyền rộng trên máy dùng chung chỉ để có thêm mẫu.

## 7. Công cụ hệ điều hành và JVM

JFR và profiler Java cho biết stack trong JVM. Công cụ hệ điều hành giúp xác định process/thread nào đang dùng CPU và liệu kernel, native code hoặc quota có ảnh hưởng hay không.

### Linux

Xem mức sử dụng CPU theo thread:

~~~bash
top -H -p <pid>
~~~

Hoặc dùng pidstat nếu đã cài:

~~~bash
pidstat -t -p <pid> 1
~~~

Để thu mẫu bằng Linux perf:

~~~bash
perf record -F 99 -g -p <pid> -- sleep 30
perf report
~~~

Tần số 99 Hz chỉ là ví dụ; chọn tần số phù hợp với overhead và quyền của môi trường. perf có thể cần quyền truy cập performance counters, kernel symbols và debug symbols. Khi thiếu symbol, stack native có thể hiện địa chỉ hoặc frame không rõ tên.

### Windows và macOS

Trên Windows, Task Manager và Resource Monitor giúp xác định process có CPU cao; Windows Performance Recorder/Analyzer có thể cung cấp phân tích sâu hơn ở cấp hệ điều hành. Với stack Java, JFR/JMC hoặc profiler tương thích JVM thường hữu ích hơn việc chỉ xem process CPU.

Trên macOS, Activity Monitor hỗ trợ xác định process đang dùng CPU; các công cụ sampling/profile của hệ điều hành có thể bổ sung góc nhìn native. Kiểm tra khả năng và quyền của phiên bản công cụ trước khi capture.

### Thread dump không phải CPU profile

Có thể lấy thread dump từ JVM:

~~~bash
jcmd <pid> Thread.print
~~~

Thread dump là ảnh chụp trạng thái thread tại một thời điểm. Nó hữu ích để tìm deadlock, thread bị BLOCKED hoặc chờ lâu, nhưng một lần dump không đo được tỷ lệ CPU theo method. Có thể lấy nhiều dump cách nhau một khoảng thời gian để so sánh trạng thái, song CPU sampling vẫn phù hợp hơn để tìm hot method.

Nếu cần đối chiếu thread Linux với thread Java, có thể dùng native thread ID hiển thị trong thread dump khi JDK cung cấp. Chuyển đổi giữa decimal TID của hệ điều hành và giá trị hexadecimal nid cần thực hiện đúng định dạng; không suy luận chỉ từ tên thread.

## 8. Phân biệt CPU hotspot với contention

CPU cao và contention là hai dạng vấn đề khác nhau, dù chúng có thể xuất hiện cùng lúc.

**CPU hotspot** thường có nhiều mẫu CPU tập trung ở một hoặc vài method đang thực thi. Ví dụ: parse payload lớn, nén ở mức cao, vòng lặp tính toán hoặc chuyển đổi dữ liệu lặp lại.

**Contention** xảy ra khi nhiều thread cần cùng một tài nguyên đồng bộ hoặc phải chờ nhau. Một thread chờ monitor thường không tiêu thụ nhiều CPU trong thời gian chờ; thread khác có thể đang giữ lock và chạy CPU hoặc cũng đang chờ tài nguyên khác.

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| CPU cao, execution samples tập trung ở một method | Xem thuật toán, dữ liệu, số lần gọi và allocation của method |
| Nhiều thread BLOCKED trên cùng monitor | Tìm lock owner, critical section và mức độ chia sẻ |
| Nhiều thread WAITING/TIMED_WAITING hoặc park | Xem queue, executor, semaphore, I/O và điều kiện đánh thức |
| Wall profile cao nhưng CPU profile thấp | Xem thời gian chờ network, database, lock hoặc scheduler |
| CPU cao và monitor contention cùng xuất hiện | Kiểm tra lock holder có làm tính toán dài trong critical section không |

JFR có thể cung cấp jdk.JavaMonitorEnter, jdk.ThreadPark và các event liên quan đến thread. Một số sự kiện có ngưỡng ghi nhận hoặc điều kiện bật riêng; không thấy event không chứng minh rằng contention không tồn tại.

Khi nghi ngờ lock contention:

1. Xem thread nào chờ và thread nào đang giữ lock.
2. Đo thời gian chờ và số lần chờ.
3. Kiểm tra công việc thực hiện bên trong critical section.
4. Xác định có thể rút ngắn vùng khóa hoặc giảm chia sẻ trạng thái không.
5. Capture lại sau thay đổi để xác minh cả CPU lẫn wall-clock latency.

Không tối ưu bằng cách bỏ synchronization nếu điều đó làm mất tính đúng đắn dữ liệu. Chỉ thay đổi lock strategy sau khi hiểu invariant cần bảo vệ.

## 9. Kiểm tra CPU quota và throttling trong container

Một process có thể cần nhiều CPU hơn quota được cấp. Khi container bị throttling, thread có thể có công việc sẵn sàng chạy nhưng bị giới hạn thời gian CPU bởi cgroup. CPU profile chỉ cho thấy những gì thực thi được; nó không tự giải thích toàn bộ thời gian bị throttling.

Với cgroup v2, có thể xem giới hạn và thống kê CPU từ:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

cpu.max thể hiện quota và period; cpu.stat có các bộ đếm như thời gian sử dụng, số period và số lần throttling. Vị trí file có thể khác nếu process ở cgroup con hoặc runtime mount cgroup theo cách riêng.

Với cgroup v1, các file thường dùng gồm cpu.cfs_quota_us, cpu.cfs_period_us và cpu.stat. Có thể dùng docker stats hoặc metric của nền tảng container để quan sát CPU usage và throttling.

Trong Kubernetes, đối chiếu:

- CPU request và CPU limit của container.
- CPU usage theo thời gian.
- Metric throttled periods/time nếu hệ thống giám sát cung cấp.
- Số replica, mức tải và thời điểm scale.
- CPU của node để phát hiện tranh chấp ở cấp host.

Nếu JFR cho thấy các method có CPU samples tập trung và container thường xuyên throttled, có thể ứng dụng vừa có hot path vừa thiếu CPU quota. Nếu CPU process thấp nhưng p99 cao, hãy xem queue, downstream và lock trước khi tăng CPU limit.

## 10. Quy trình thu thập và phân tích một phiên CPU profile

Một quy trình có thể lặp lại giúp so sánh kết quả giữa các lần chạy:

1. **Xác định triệu chứng**: CPU process cao, p95/p99 tăng, throughput giảm hay thread chờ lâu.
2. **Chọn thời điểm**: capture trong lúc triệu chứng thực sự xảy ra và workload ổn định đủ lâu.
3. **Ghi baseline**: JDK, phiên bản ứng dụng, CPU quota, memory limit, tải, concurrency và kích thước payload.
4. **Bắt đầu recording**: dùng JFR profile trong thời gian ngắn phù hợp hoặc profiler chuyên dụng.
5. **Thu metric đồng thời**: CPU process/container, throughput, latency, GC, thread và throttling.
6. **Phân tích hot stacks**: tìm method có nhiều mẫu, phân biệt self/inclusive và xác định caller.
7. **Kiểm tra giả thuyết**: đối chiếu CPU profile với wall, lock, allocation hoặc OS profile.
8. **Thay đổi có mục tiêu**: sửa một nguyên nhân có bằng chứng, tránh thay nhiều yếu tố cùng lúc.
9. **Đo lại**: dùng workload và môi trường tương đương, so sánh throughput, p95/p99 và CPU/request.

Không lấy một bản ghi khi ứng dụng vừa khởi động rồi kết luận đó là profile production. Warm-up, JIT compilation, class loading và cache initialization có thể làm mẫu khác đáng kể so với trạng thái ổn định. Nếu startup là vấn đề cần điều tra, hãy ghi rõ mục tiêu là startup profiling.

## 11. Giảm overhead và bảo vệ dữ liệu profile

Profiler tạo thêm công việc. Mức overhead phụ thuộc event, tần số lấy mẫu, số thread, stack depth, output và môi trường. Để giảm tác động:

- Bắt đầu với recording ngắn và cấu hình phù hợp như JFR profile.
- Chỉ bật event chi tiết khi có câu hỏi chẩn đoán cụ thể.
- Tránh nhiều profiler cùng lấy mẫu với tần số cao trong một lần chạy.
- Theo dõi CPU, latency và GC trước, trong và sau capture.
- Dùng recording liên tục có giới hạn dung lượng và tuổi.
- Lặp lại capture nếu kết quả bất thường hoặc số mẫu quá ít.

File JFR và flame graph có thể chứa tên class, method, đường dẫn, thông tin exception, chuỗi hoặc metadata môi trường tùy event được bật. Hãy:

- Lưu file ở vị trí có quyền truy cập phù hợp.
- Chỉ chia sẻ cho người cần điều tra.
- Tuân thủ chính sách lưu giữ và xóa dữ liệu vận hành.
- Kiểm tra nội dung trước khi đính kèm vào ticket hoặc gửi ra ngoài tổ chức.
- Tránh bật event có thể ghi dữ liệu nhạy cảm nếu không cần cho chẩn đoán.

Không đưa recording production lên dịch vụ phân tích bên ngoài nếu chưa được phép theo chính sách dữ liệu của tổ chức.

## 12. Ví dụ diễn giải kết quả

Giả sử một dịch vụ có CPU container gần giới hạn, p99 latency tăng và throughput không tăng dù số request tiếp tục tăng. JFR được ghi trong 60 giây cho thấy:

- Nhiều execution samples tập trung ở hàm parse và validation.
- Một nhánh regex validation chiếm phần lớn self samples.
- CPU load của process cao trong cùng khoảng thời gian.
- Số allocation tăng do parser tạo object trung gian.
- Không có bằng chứng nổi bật về monitor contention trong recording.

Giả thuyết hợp lý là parse/validation đang tiêu thụ nhiều CPU và tạo allocation lớn. Bước tiếp theo là kiểm tra regex với dữ liệu đại diện, đánh giá độ phức tạp của pattern và loại bỏ lượt chuyển đổi không cần thiết nếu có bằng chứng. Sau thay đổi, đo lại CPU/request, allocation bytes/op và p95/p99 trong cùng workload.

Một tình huống khác có CPU process thấp nhưng p99 cao. CPU profile không có hot method nổi bật, trong khi wall profile cho thấy nhiều thread chờ connection pool. Khi đó, tăng CPU hoặc tối ưu parser không giải quyết đúng nguyên nhân; cần kiểm tra pool capacity, thời gian giữ connection, query và timeout.

Ví dụ cho thấy profiler chỉ là một phần của chẩn đoán. Kết luận cần dựa trên nhiều tín hiệu có cùng khoảng thời gian và cùng workload.

## 13. Checklist trước và sau khi capture

- [ ] Đã xác định đúng PID và môi trường JVM cần đo.
- [ ] Đã ghi lại JDK, phiên bản ứng dụng và giới hạn CPU/container.
- [ ] Đã chọn CPU, wall, allocation hoặc lock profile theo triệu chứng.
- [ ] Recording có thời lượng và dung lượng giới hạn.
- [ ] Đã thu metric CPU, throughput, latency và GC cùng thời điểm.
- [ ] Đã kiểm tra execution samples và event cần thiết có trong file.
- [ ] Đã phân biệt self time với inclusive time.
- [ ] Đã kiểm tra thread state, lock wait và CPU throttling khi cần.
- [ ] Đã kiểm tra overhead của profiler trong lúc capture.
- [ ] File profile được lưu và chia sẻ theo chính sách dữ liệu.
- [ ] Đã đo lại bằng workload tương đương sau khi thay đổi.

JFR là điểm khởi đầu phù hợp để thu thập bằng chứng từ JVM; async-profiler và công cụ hệ điều hành bổ sung góc nhìn về wall time, allocation, lock, native code và CPU scheduling. Kết hợp các nguồn dữ liệu này giúp xác định đúng hot path hoặc điểm chờ, từ đó xử lý CPU saturation và contention dựa trên bằng chứng.
