# Đọc hồ sơ thực thi để tìm vòng lặp và phép biến đổi tốn chi phí

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **hồ sơ thực thi (execution profile)** là gì, nó đo được điều gì và vì sao một danh sách hàm chậm không tự chỉ ra nguyên nhân gốc.
- Phân biệt **CPU time, wall-clock time, thời gian chờ, allocation, GC, I/O, lock contention** và các giới hạn do băng thông bộ nhớ.
- Đọc **flame graph, call tree, top methods, timeline và allocation profile**, xác định sự khác biệt giữa **self time** và **inclusive/total time**.
- Truy theo một **đường gọi nóng (hot path)** đến vòng lặp, phép lọc, chuyển kiểu, parse, copy, sort, group hoặc tạo đối tượng trung gian thực sự tốn chi phí.
- Dùng công cụ phù hợp với JVM/Java, chẳng hạn **Java Flight Recorder (JFR)**, **Java Mission Control (JMC)**, sampling profiler và phép đo có kiểm soát, để đặt rồi kiểm tra giả thuyết.
- Nhận ra **nhiễu phép đo**, phương thức bị inline, khoảng lấy mẫu, GC, CPU throttling, dữ liệu không đại diện và rủi ro khi suy luận nhân quả từ profile.
- Kết nối kết quả profile với các quyết định **DATA_ORIENTED_PROGRAMMING**: AoS/SoA, tách dữ liệu nóng/lạnh, batching, ECS, SIMD, giảm object trung gian và chuyển phép xử lý đến nơi dữ liệu đang ở.
- Thiết kế vòng lặp cải tiến **đo baseline → đọc bằng chứng → thay đúng một giả thuyết → kiểm tra correctness → đo lại đầu-cuối**, thay vì tối ưu theo trực giác.

Bài thuộc chương **Chẩn đoán** của module **DATA_ORIENTED_PROGRAMMING**. Tư duy lấy dữ liệu làm trung tâm hướng đến hợp đồng rõ ràng, giảm trạng thái biến đổi khó kiểm soát và tách các phép xử lý khỏi biểu diễn dữ liệu. Đồng thời, module quan tâm cách dữ liệu nằm trong bộ nhớ, cache locality, ECS, batch và SIMD. Tuy nhiên, **layout đẹp không bảo đảm chương trình nhanh**; trước hết phải có bằng chứng về vòng lặp và phép biến đổi đang tiêu tốn tài nguyên.

## 1. Tình huống: tối ưu vòng for nhưng báo cáo vẫn chậm

Một dịch vụ Java xử lý 5 triệu bản ghi tiến độ học viên. Mỗi đêm, job thực hiện:

~~~text
Database rows
    |
    v
ORM/JDBC mapping
    |
    v
Normalize records
    |
    v
Filter progress < 40
    |
    v
Group by courseId
    |
    v
Serialize report
    |
    v
Object storage
~~~

Nhóm phát triển nghi ngờ vòng **for** lọc tiến độ chậm. Họ thay for bằng một vòng sử dụng vector operations, nhưng tổng thời gian job gần như không đổi.

Một profile phù hợp có thể phát hiện:

- Phần lớn **CPU samples** nằm trong parse/convert String, không ở phép so sánh số.
- Nhiều byte cấp phát đến từ tạo list và DTO trung gian.
- Thời gian **wall-clock** chủ yếu là đợi database/network hoặc sink.
- Một số task chờ lock hoặc queue, trong khi hot kernel thực sự sử dụng rất ít CPU.

Nếu không phân biệt loại chi phí, có thể dành nhiều ngày để cải thiện một hàm chỉ chiếm phần rất nhỏ thời gian hoàn thành.

**Câu hỏi cốt lõi không phải “hàm nào trông phức tạp?” mà là “thời gian và tài nguyên đang tiêu ở đâu, vì sao, với dữ liệu và tải nào?”**

### 1.1. Triệu chứng không phải nguyên nhân

| Triệu chứng | Một số nguyên nhân khả dĩ | Cần kiểm tra thêm |
|---|---|---|
Job xử lý lâu | CPU, chờ DB, network, lock, GC, I/O | Wall time + CPU + timeline |
CPU cao | Parse, mã hóa, sort, vòng lặp số, GC, spin | CPU samples và CPU usage |
GC nhiều | Nhiều object tạm, heap nhỏ, retained objects | Allocation và GC events |
Heap ổn nhưng RSS cao | Native/direct buffers, mapping, stacks | JVM/native/OS memory |
Một thread RUNNABLE | Có thể đang tính hoặc đợi native I/O tùy trạng thái/công cụ | Stacks theo thời gian, CPU samples |
Tăng threads mà không nhanh | Contention, memory bandwidth, DB limit, queue | Thread states, locks, throughput |
SoA kernel nhanh nhưng job không nhanh | Conversion, parse, I/O chiếm lớn | Profile end-to-end, Amdahl |

Đây là các **giả thuyết**, không phải chẩn đoán cuối cùng. Một profile chỉ có ý nghĩa trong ngữ cảnh workload và loại mẫu được thu thập.

## 2. Hồ sơ thực thi khác gì đo thời gian?

### 2.1. Đo tổng thời gian trả lời “bao lâu?”

Ví dụ:

~~~text
Job A:
  bắt đầu 01:00:00
  hoàn thành 01:03:20
  elapsed = 200 giây
~~~

Đây là **wall-clock elapsed time**. Nó nói job mất bao lâu theo đồng hồ, nhưng chưa nói 200 giây đó là tính toán, chờ hay ngừng chạy.

### 2.2. Profile trả lời “ở đâu, thuộc loại chi phí gì?”

Profiler thu các mẫu hoặc sự kiện về stack, method, object allocations, lock, I/O và thời gian. Một profile CPU có thể chỉ ra các stack thường được CPU thực thi; allocation profile chỉ ra đường gọi tạo memory; wall-clock profile có thể bao gồm cả những trạng thái chờ tùy công cụ và cấu hình.

Một profile hợp lý kết hợp với:

- **Số liệu tổng**: wall time, CPU time, throughput, latency.
- **Context**: JDK, kích thước dữ liệu, hệ điều hành, traffic.
- **Stack**: đường gọi dẫn tới đoạn tốn chi phí.
- **Timeline**: chi phí xuất hiện ở pha nào.
- **Số liệu thành phần**: số row, byte parse, number of allocations, network I/O.

### 2.3. Sampling và instrumentation

**Sampling profiling:** định kỳ thu stack/thread state hoặc sự kiện theo một chính sách lấy mẫu. Thường có overhead thấp hơn tracing mọi lời gọi, nhưng chỉ ước lượng theo mẫu và có thể bỏ sót hoạt động hiếm/ngắn.

**Instrumentation/tracing:** đặt điểm quan sát tại đầu/cuối hoặc ở các operation/sự kiện cụ thể. Có thể cho biết thời lượng và quan hệ gọi chi tiết, nhưng overhead và lượng dữ liệu có thể lớn, nhất là với hàm rất ngắn được gọi hàng triệu lần.

Không nên coi:

~~~text
100 samples tại method X
~~~

là bằng chứng method X được gọi đúng **100 lần**. Số samples khác số invocations.

### 2.4. Thời gian lấy mẫu và phạm vi

Một profile chụp 30 giây giữa job chỉ mô tả **những gì xảy ra trong 30 giây đó**. Nếu job có ba pha nạp, xử lý, ghi, việc chỉ lấy mẫu pha xử lý không cho phép kết luận toàn job.

Trước khi thu profile, hãy xác định:

1. Bài toán là **CPU**, **wall-clock latency**, **allocation** hay **blocking**?
2. Cần quan sát **startup**, **steady state** hay một pha batch?
3. Dữ liệu thực sự đại diện không?
4. Có bao nhiêu thread/worker; thread nào liên quan?
5. Profile sẽ kéo dài bao lâu và cần bảo vệ dữ liệu nhạy cảm nào?

## 3. CPU time, wall-clock, blocked time và waiting time

### 3.1. Wall-clock time

**Wall-clock** là thời gian trôi qua ngoài thực tế từ bắt đầu đến kết thúc operation.

~~~text
T0 ---- CPU ---- wait DB ---- CPU ---- wait sink ---- T1

Wall time = T1 - T0
~~~

Wall time thường là điều người dùng nhận thấy, nhưng không phải toàn bộ thời gian đó CPU đang chạy.

### 3.2. CPU time

**CPU time** xấp xỉ thời gian CPU đã thực sự thực thi cho một thread hoặc một tiến trình theo bộ đếm đang dùng. Nó không tính cùng cách các khoảng thread đang đợi network/lock.

Nếu bốn worker chạy song song trong 10 giây wall time, tổng **CPU time** của chúng có thể lớn hơn 10 giây. Vì vậy không lấy tổng CPU time của nhiều thread rồi so trực tiếp bằng wall time như hai số luôn bằng nhau.

### 3.3. Blocked và waiting

Một worker có thể:

- **BLOCKED** chờ monitor lock trong Java.
- **WAITING/TIMED_WAITING** chờ điều kiện, future, sleep hoặc queue.
- Chờ socket, disk I/O hoặc native syscall dưới các trạng thái khác nhau tùy JVM/OS.

Thread state là **tín hiệu hỗ trợ**, không phải bản phân loại đầy đủ mọi CPU/I/O/lock bottleneck. Một thread được hệ điều hành coi runnable có thể chưa thực sự đang dùng CPU tại thời điểm lấy mẫu.

### 3.4. Khi nào chọn CPU profile?

Dùng CPU profile khi:

- CPU utilization cao.
- Muốn tìm đường gọi thực thi mã máy nhiều nhất.
- Muốn kiểm tra tính toán, parse, encode, vòng lặp hoặc serialization.

Một CPU profile có thể **không thấy rõ** 15 giây thread chờ database nếu trong thời gian đó CPU không chạy.

### 3.5. Khi nào chọn wall-clock/off-CPU?

Dùng wall-clock hoặc off-CPU profiling (nếu công cụ hỗ trợ đúng theo platform) khi:

- Request mất lâu nhưng CPU không cao.
- Nghi ngờ queue, lock, I/O hoặc sleep.
- Cần thấy đường chờ và thời gian bị giữ lại.

Chú ý **wall-clock sampling, off-CPU event tracing và JVM thread-state sampling không hoàn toàn cùng phương pháp**; chọn đúng công cụ và kiểm tra stack có bao phủ đoạn chờ mong muốn hay không.

### 3.6. Ví dụ: cùng 10 giây, hai nguyên nhân khác

~~~text
Case A:
  CPU busy:  9,5 s
  Wait:      0,5 s
  Wall:     10,0 s

Case B:
  CPU busy:  1,0 s
  Wait:      9,0 s
  Wall:     10,0 s
~~~

Nếu chỉ nhìn wall time, hai case giống nhau. Nhưng ở A, tối ưu CPU kernel có khả năng đáng thử; ở B, cần tìm điều kiện chờ.

Các con số minh họa giả định một đường thực thi tuần tự để dễ hiểu, không phải phép cộng tổng CPU nhiều thread trong một workload song song.

## 4. Trước profile: đặt baseline và bộ số liệu chẩn đoán

Một baseline đủ tốt cần xác định:

| Nhóm | Số liệu cần giữ |
|---|---|
| **Workload** | Rows, bytes, tỉ lệ filter, số tenant, batch size |
| **Chính xác** | Output count/checksum, schema, số row trùng/thiếu |
| **Latency** | Tổng thời gian, p50/p95/p99 nếu là requests |
| **Throughput** | Rows/s, bytes/s, operations/s |
| **CPU** | User/system CPU, CPU utilization, throttling |
| **Memory** | Heap live, allocation rate, GC count/pause, RSS |
| **I/O** | DB query time, network bytes, disk bytes, queue lag |
| **Concurrency** | Active workers, blocked threads, queue depth |
| **Profiler** | Công cụ, mode, sample interval/frequency, duration |
| **Environment** | JDK/JVM, CPU, OS, build, input revision |

### 4.1. Chỉ số kết quả là một phần của baseline

Không tối ưu một phép biến đổi mà quên kiểm tra output. Ví dụ:

~~~text
Input: 5.000.000 enrollments
Expected: 5.000.000 được kiểm tra
Behind-threshold: 1.240.000
Checksum: theo hợp đồng dữ liệu thực
~~~

Nếu code mới xử lý thiếu 200.000 row nên nhanh hơn, đó không phải cải tiến hiệu năng hợp lệ.

### 4.2. Định nghĩa nút thắt

**Bottleneck** là tài nguyên hoặc phần công việc đang giới hạn mục tiêu hiệu năng ở thời điểm và workload cụ thể.

- CPU profile cho biết nhiều CPU được sử dụng ở một method; nó chưa chứng minh tối ưu method ấy sẽ giảm wall time tương ứng.
- Allocation cao có thể gây GC, nhưng nếu GC chiếm rất ít thời gian, giảm allocation có thể không cải thiện latency đáng kể.
- Một query chiếm 90% request latency có thể là bottleneck, dù Java method gọi query chỉ xuất hiện vài samples CPU.

### 4.3. Dùng baseline để định nghĩa câu hỏi

Ví dụ:

> Trong job 5 triệu row, 60% CPU samples nằm ở đường parse String và dựng object. Nếu bỏ bước tạo list trung gian, allocation B/row và wall time toàn pipeline có giảm mà kết quả giữ nguyên không?

Câu hỏi này có thể được kiểm chứng. “Java Stream chậm” là phát biểu quá rộng và không dựa trên phạm vi cụ thể.

## 5. Ba cách hiển thị phổ biến: top methods, call tree và flame graph

### 5.1. Top methods

Ví dụ dữ liệu giả định:

| Method | CPU samples | Phần trăm mẫu |
|---|---:|---:|
| String parsing path | 4.200 | 42% |
| Serialization path | 2.500 | 25% |
| Sort/aggregation path | 1.500 | 15% |
| Other | 1.800 | 18% |
| **Tổng** | **10.000** | **100%** |

Top methods giúp đặt câu hỏi tiếp, nhưng không bảo đảm mỗi method có cùng số invocation hoặc cùng thời gian tự thực thi. Cần biết bảng hiển thị **self samples**, **inclusive samples** hay một bộ đếm khác.

### 5.2. Call tree

~~~text
runReport()
  |
  +-- loadRows()
  |     +-- executeQuery()
  |     +-- decodeRow()
  |           +-- parseNumber()
  |
  +-- transform()
  |     +-- filterRows()
  |     +-- groupByCourse()
  |
  +-- writeReport()
        +-- serialize()
        +-- sendToStorage()
~~~

Call tree cho biết **method được gọi từ đâu**. Một method dùng nhiều CPU khi đi từ đường A nhưng ít khi đi từ đường B có thể cần tối ưu riêng cho A.

Với recursion hoặc nhiều caller, profiler có thể hiển thị nhiều node đại diện cùng method dưới các nhánh khác nhau.

### 5.3. Flame graph

Flame graph cổ điển thường xếp các stack frame thành những hình chữ nhật:

~~~text
                +----------- parseNumber ----------+
      +------------ decodeRow -----------+         |
+--------------------- loadRows --------------------+
|                     runReport()                    |
+----------------------------------------------------+
~~~

Tùy công cụ và mode:

- **Chiều ngang** biểu diễn tỉ lệ mẫu hoặc trọng số được gom vào stack; không mặc định là trục thời gian từ trái sang phải.
- **Chiều dọc** biểu diễn độ sâu stack/call relationship.
- Một khung càng **rộng** thường xuất hiện trong nhiều samples hoặc tiêu tốn nhiều trọng số của profile.
- Màu sắc thường phục vụ khả năng phân biệt, **không nhất thiết** biểu diễn nóng/lạnh theo một quy ước chung.

**Flame graph không tự cho biết số lần gọi**, và một khung rộng ở đáy không chứng minh dòng mã của chính method ấy tốn CPU: chi phí có thể nằm ở descendants.

### 5.4. Flame chart khác flame graph

**Flame chart** có thể dùng trục thời gian nằm ngang, hiển thị thứ tự hoạt động theo thời gian. **Flame graph** gộp stack samples để biểu diễn phân bố trọng số.

Không suy “bên phải diễn ra muộn hơn” khi đang nhìn một flame graph tổng hợp.

### 5.5. Truy vấn một hotspot qua stack

Quy trình đọc:

1. Xác định profile đang đo **CPU, wall, allocation hay lock**.
2. Chọn vùng rộng hoặc node có nhiều samples.
3. Đi từ root/caller xuống **đường xử lý nghiệp vụ**.
4. Tìm nơi phát sinh loop, parse, copy, sort, temporary allocation.
5. Xem **self vs inclusive** để biết thời gian thuộc method hay các method được gọi.
6. Liên hệ với input size, số row và tần suất gọi.
7. Viết một giả thuyết có thể đo lại.

Không bắt đầu bằng đổi code ở tên method đầu tiên nhìn thấy.

## 6. Self time và inclusive time: đừng nhầm người gọi với người tiêu tốn

**Self time** (exclusive) xấp xỉ thời gian/mẫu quy cho chính khung method, không tính descendants theo định nghĩa của profiler.

**Inclusive time** tính cả thời gian/mẫu của những lời gọi bên dưới method trong call stack.

### 6.1. Ví dụ giả định

~~~text
report()
  transform()                    inclusive 70%
    parsePayload()               inclusive 55%
      decodeUtf8()               self      40%
    aggregate()                  self      10%
  publish()                      inclusive 25%
  other()                        inclusive 5%
~~~

Từ đây:

- **transform()** xuất hiện trong 70% mẫu không có nghĩa code của chính transform() tự thực thi chiếm 70%.
- Điểm đáng xem sâu là **decodeUtf8()** hoặc đường parse bao quanh nó.
- Nếu chuyển một đoạn tính toán nhỏ trong aggregate() từ scalar sang SIMD, giới hạn tác động đến toàn job có thể thấp hơn mong đợi.

### 6.2. Hai cách hiển thị cùng một chi phí

Một call tree có thể ghi:

~~~text
transform()  70% inclusive
parse()      55% inclusive
decode()     40% self
~~~

Không được cộng **70 + 55 + 40 = 165% CPU** rồi kết luận profiler lỗi. Các số inclusive **chồng lấn theo tổ tiên–con cháu**. Chỉ cộng những nhóm **loại trừ nhau, cùng phương pháp và cùng mẫu số** nếu muốn tổng.

### 6.3. Self time 0 không chứng minh method không quan trọng

Một orchestration method có thể rất ít self CPU nhưng quyết định:

- Số lần gọi parser.
- Kích thước batch.
- Việc có tạo list trung gian hay không.
- Thứ tự của các phép biến đổi.

Tối ưu **mô hình gọi và luồng dữ liệu** tại orchestration có thể loại bỏ cả một nhánh chi phí, dù self time tại đó gần bằng 0.

### 6.4. Inlining và stack representation

JIT có thể **inline** một method, nên call tree/profile có thể hiển thị method theo cách phụ thuộc hỗ trợ của công cụ và metadata JVM. Stack có thể thiếu frame mong đợi hoặc gán chi phí cho caller.

Trước khi kết luận “method X không còn tồn tại”, hãy xét inlining, sampling mode, native frames, symbol resolution và công cụ đang dùng.

### 6.5. Profiler của từng phiên bản có quy tắc khác

Một số công cụ hiển thị **samples**, một số hiển thị **estimated CPU time**, một số hiển thị **allocation bytes**. “Self” và “total” phải đọc cùng **đơn vị và mẫu số** được tool ghi.

Đừng trộn **42% CPU samples** với **42% allocated bytes** như cùng một ý nghĩa.

## 7. Timeline: tìm đúng pha thay vì đo gộp toàn bộ

Giả sử job gồm ba pha:

~~~text
Time:   0s             20s           65s             90s
        |---------------|-------------|---------------|
        Load            Transform     Publish

CPU:      thấp              cao            thấp
I/O:      cao               thấp           cao
Alloc:    vừa               cao            vừa
~~~

Một CPU profile của **transform** sẽ hữu ích để tìm hot loops. Nhưng nếu SLA là giảm tổng job từ 90 xuống 60 giây, có thể cần tối ưu **load** hoặc **publish** hơn, tùy giới hạn thực.

### 7.1. Lấy mẫu theo các pha

Trong công cụ có timeline, hãy lọc các cửa sổ:

- **Startup/loading**: class loading, DB connection, parse, data conversion.
- **Kernel**: filter, map, aggregation, sorting.
- **Output**: serialization, network, disk, transaction.
- **GC/pauses**: allocation spikes và pause windows.

Profile tổng kết hợp timeline có thể phát hiện một phương thức chỉ nóng ở pha chuẩn bị nhưng không nóng ở pha tính toán.

### 7.2. Thời gian chờ giữa các batch

Một queue có thể làm worker rảnh 80% thời gian vì producer không cung cấp đủ data. Khi đó tăng SIMD cho worker không giúp throughput.

Ngược lại, producer có thể blocked do bounded queue đầy vì sink chậm; CPU profile của producer có thể khá yên tĩnh dù hệ thống bị nghẽn.

Hãy đo **queue depth, thời gian chờ, throughput per stage** để xác định nơi có ràng buộc tốc độ.

### 7.3. Nhìn mức đỉnh, không chỉ trung bình

Một batch nhỏ hoạt động tốt, nhưng các batch chứa record lớn có thể làm:

- Chậm parse bất thường.
- Tăng allocation.
- Trigger GC hoặc spill/sort.
- Vượt giới hạn byte dù chưa vượt giới hạn số row.

Lấy mẫu nhiều batch đại diện, ghi kích thước **row count và bytes**; không gộp các batch khác nhau thành một số trung bình duy nhất.

## 8. Thu hồ sơ thực thi JVM bằng Java Flight Recorder

**Java Flight Recorder (JFR)** là cơ chế ghi sự kiện/quan sát có trong những JDK phù hợp. Với **JDK 17**, có thể sử dụng JFR và công cụ dòng lệnh **jfr**, kết hợp **Java Mission Control (JMC)** để phân tích trực quan.

JFR phù hợp để quan sát nhiều loại sự kiện:

- Execution samples và thông tin thread liên quan.
- GC, heap, class loading, JIT compilation tùy cấu hình.
- Một số allocation events, synchronization events và I/O events nếu đã bật.
- Timeline nhằm đối chiếu các pha job.

**Không phải mọi event đều được thu với mọi settings.** Số liệu có mặt phụ thuộc JDK, event settings, duration và cách workload diễn ra.

### 8.1. Ghi từ lúc khởi chạy

Ví dụ cho một chương trình Java đã đóng gói thành JAR:

~~~text
java -XX:StartFlightRecording=filename=diagnostics.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Điều kiện:

- Ứng dụng chạy bằng JDK/JVM có JFR.
- Tên file, quyền ghi và dung lượng lưu trữ phù hợp.
- Profile settings được cho phép trong môi trường.
- Cấu hình startup và đường khởi chạy tương ứng chương trình thật.

**settings=profile** thường bật nhiều quan sát hơn settings ít chi tiết, nên cần đánh giá overhead. Không giả định cùng một file setting là lựa chọn an toàn cho mọi service nhạy latency.

### 8.2. Bắt đầu ghi cho tiến trình đang chạy

Trên máy có **jcmd** tương thích và quyền kết nối JVM đích, ví dụ:

~~~text
jcmd <pid> JFR.start name=diagnostics settings=profile duration=60s filename=diagnostics.jfr
~~~

**<pid>** là ký hiệu thay thế bằng PID thật của Java process, **không phải chuỗi nhập nguyên văn vào shell**. Có thể dùng **jcmd -l** trong môi trường cho phép để xem tiến trình Java.

Việc attach, quyền truy cập, container PID namespace và policy có thể khiến jcmd không hoạt động trong một số môi trường.

### 8.3. Đọc bằng jfr

Trên JDK hỗ trợ công cụ **jfr**:

~~~text
jfr summary diagnostics.jfr
~~~

Lệnh hiển thị tổng quan loại event, số lượng và thông tin file. Muốn kiểm tra một loại event cụ thể:

~~~text
jfr print --events jdk.ExecutionSample diagnostics.jfr
~~~

Khi file có nhiều mẫu, output có thể rất dài; nên dùng bộ lọc hay công cụ trực quan. Nếu một event không xuất hiện, **không kết luận sự kiện đó không hề xảy ra**: có thể event chưa bật, không được lấy mẫu hoặc không có trong khoảng ghi.

### 8.4. Mở trong JMC

Với Java Mission Control được cài và hỗ trợ file JFR:

1. Mở recording **diagnostics.jfr**.
2. Xem **overview/timeline** để tìm khoảng CPU, GC, I/O hoặc thread state bất thường.
3. Xem các **method profiling / execution samples** và call stacks.
4. Lọc theo thread hoặc cửa sổ thời gian liên quan job.
5. Xem allocation/GC events nếu đã được ghi.
6. Ghi lại những hotspot và giả thuyết trước khi thay code.

Tên tab/menu trong JMC có thể thay đổi theo phiên bản. JMC giúp hiển thị, không tự bảo đảm profiling đã thu đủ bằng chứng cho một hot method.

### 8.5. Ưu điểm và giới hạn

JFR tích hợp khá tự nhiên với hệ sinh thái JVM và có thể kết hợp nhiều event vào cùng timeline. Tuy nhiên:

- **CPU sampling** không trực tiếp thấy tất cả đoạn chờ I/O.
- Có thể chưa đủ độ chi tiết để biết một vòng lặp CPU ngắn bị giới hạn bởi cache hay instruction pipeline.
- Event allocation/sampling có thể không ghi chính xác mọi object nhỏ.
- Recording có overhead và có thể chứa thông tin nhạy cảm trong stack, class, exception hoặc event context.

Với hotspot khó phân biệt, có thể cần profiler khác, benchmark đối chứng hoặc chỉ số hiệu năng phần cứng; không ép JFR trả lời mọi câu hỏi.

## 9. Sampling profiler, async-profiler và ý nghĩa event mode

Ngoài JFR, các sampling profiler có khả năng tạo flame graph và hỗ trợ những loại dữ liệu khác nhau. **async-profiler** là một công cụ được dùng trong nhiều ứng dụng Java/HotSpot, có các chế độ CPU, allocation, lock và wall tùy phiên bản/hệ điều hành.

### 9.1. CPU sampling

Một profile ở chế độ CPU thường hướng đến stack nơi CPU đang thực thi. Khi thấy phương thức **StringLatin1.indexOf**, **HashMap.putVal**, một phép sort hoặc mã code của ứng dụng trong nhiều mẫu, cần truy ngược caller để xác định **vì sao workload gọi đường đó nhiều**.

Không suy rằng một method được lấy mẫu 40% tương đương method ấy tiêu tốn đúng 40% wall time của request.

### 9.2. Allocation profiling

Allocation profile tập trung vào **nơi vùng nhớ/object được cấp phát**; một flame graph allocation có thể hiển thị **số byte được cấp**, không phải CPU time.

Ví dụ:

~~~text
runJob()
  normalizeRows()
    createDto()          nhiều allocated bytes
    createTemporaryList()
~~~

Nếu mỗi row tạo ba object trung gian, allocation có thể tăng cùng N. Tuy nhiên:

- Nhiều allocation không tự đồng nghĩa GC đã là bottleneck.
- Ít allocated bytes không tự đồng nghĩa RAM/RSS thấp.
- Một object nhỏ sống rất lâu có thể gây vấn đề retention khác nhiều object ngắn hạn.

### 9.3. Lock profiling

Lock/monitor profiling giúp tìm đường gọi và thời điểm tranh chấp trong phạm vi công cụ hỗ trợ.

Một phương thức bị lock contention không nhất thiết tiêu nhiều CPU. Việc chỉ tối ưu toán học bên trong method khi các thread chủ yếu **đang chờ khóa** có thể không giải quyết throughput.

### 9.4. Wall/off-CPU sampling

Khi một ứng dụng wall latency cao nhưng CPU thấp, chế độ đo wall hoặc off-CPU có thể giúp tìm stack ở đoạn đợi.

Cách thu dữ liệu rất khác giữa:

- Lấy mẫu tất cả thread theo đồng hồ.
- Thu sự kiện context-switch/off-CPU của OS.
- Quan sát Java monitor hoặc virtual-thread event.

Phải đọc rõ định nghĩa mode đang dùng, vì một biểu đồ màu/chiều rộng tương tự vẫn có thể biểu diễn **đại lượng khác**.

### 9.5. Cách vận hành và rủi ro

Tùy bản async-profiler, cách khởi chạy, quyền attach, perf events, kernel settings và tên tham số có thể khác. Nên dùng hướng dẫn **đúng phiên bản công cụ** thay vì sao chép một lệnh từ môi trường khác mà chưa xác minh.

Không chủ động tăng tần suất lấy mẫu rất cao trong production trước khi đánh giá CPU overhead, kích thước recording và chính sách dữ liệu.

### 9.6. Dữ liệu có thể bị quy về native/JIT runtime

Một stack có thể có khung JIT compiled code, GC, native methods hoặc driver. Không mặc định mọi chi phí của Java đều nằm dưới tên class ứng dụng. Khi symbols thiếu hoặc inlining xảy ra, biểu đồ có thể chứa frame không rõ.

Nên kết hợp:

- Profiler stack và source line khi có.
- Bằng chứng số row/byte/call.
- GC/JIT events.
- Một benchmark nhỏ kiểm chứng phép biến đổi.

## 10. Từ call stack đến vòng lặp gây chi phí

Một hotspot có tên **processBatch** thường chỉ là điểm bắt đầu. Muốn biết loop nào cần thay, phải tìm **đơn vị công việc** đang lặp và lượng dữ liệu chảy qua nó.

### 10.1. Một đường gọi điển hình

~~~text
ReportJob.run()
  -> EnrollmentRepository.load()
  -> ProgressMapper.normalize()
  -> ProgressService.process()
       -> Stream.filter()
       -> Stream.map()
       -> Collectors.groupingBy()
  -> JsonSerializer.write()
~~~

Nếu CPU profile rộng ở **Collectors.groupingBy**:

- Có bao nhiêu row?
- Cardinality của courseId bao nhiêu?
- Mỗi row tạo bao nhiêu object?
- Có hash key hoặc string conversion lặp lại không?
- Có đang nhóm lại từ đầu cho từng request?
- Một query **GROUP BY** ở database có thay được đường xử lý không?

Nếu allocation profile rộng ở **Stream.map**, cần kiểm tra map có tạo object trung gian và kết quả có thể bỏ được không.

### 10.2. Đếm lượng công việc bằng công thức

Ví dụ một vòng lặp N row, mỗi row parse K field:

\[
W_{\mathrm{parse}}\approx N\times K
\]

nếu mỗi field được parse đúng một lần.

Nếu code vô tình parse lại 5 field cho **mỗi lần** so sánh giữa hai row trong sort, số phép parse có thể lớn hơn đáng kể, có thể liên quan:

\[
O(N\log N)\times K
\]

cho một sort so sánh thông thường, chưa tính phân bố và implementation cụ thể.

Profiler chỉ ra đoạn nóng; **đếm đơn vị công việc** giúp giải thích vì sao nó nóng và tìm cơ hội loại bỏ.

### 10.3. Loop fusion: tránh nhiều lượt quét không cần

Giả sử cần **sum** và **count progress < 40**.

Cách làm hai lượt:

~~~text
Pass 1: quét N phần tử tính tổng
Pass 2: quét N phần tử đếm tiến độ thấp
~~~

Cách một lượt:

~~~text
Pass 1:
  sum += progress
  if progress < 40: behind++
~~~

Hai cách đều có độ phức tạp **O(N)**, nhưng số lần đọc và chi phí điều phối khác nhau. Một lượt không phải lúc nào cũng nhanh hơn vì vectorization, branch/cache hoặc nhu cầu tái sử dụng dữ liệu có thể khác; phải đo.

### 10.4. Tránh tạo intermediate collections

~~~text
Input rows
  -> filter to List A
  -> map to List B
  -> group to Map C
  -> serialize
~~~

Nếu chỉ cần aggregate cuối, List A và List B có thể là dữ liệu trung gian không cần lưu. Nhưng nếu chúng còn được dùng bởi một reader khác hoặc cần cho audit, bỏ chúng phải xét hợp đồng sử dụng.

### 10.5. Truy ngược phép chuyển đổi đắt

Một CPU hotspot ở **Integer.parseInt** có thể do:

1. Dữ liệu số được lưu dưới dạng String.
2. Mỗi phép biến đổi lại parse String từ đầu.
3. Một pipeline nhiều stage parse cùng một trường nhiều lần.

Các lựa chọn đáng thử:

- Parse/validate **một lần tại ranh giới nạp**.
- Giữ dữ liệu canonical dạng int/long/float phù hợp.
- Tránh serialize rồi parse lại giữa các stage nội bộ.
- Đọc cột số trực tiếp từ JDBC thay vì qua String nếu schema là numeric.

**Không dùng parse nhanh hơn nếu dữ liệu sai định dạng hoặc mất kiểm tra bounds/overflow**.

### 10.6. Số lần gọi và thời gian mỗi lời gọi

Một method được gọi 20 triệu lần với 50 ns mỗi lần có thể tiêu CPU nhiều hơn method được gọi 5 lần với 5 ms mỗi lần. Sampling chỉ cho biết phân bố, còn profiler có invocation count/tracing hoặc counters mới hỗ trợ phân biệt cụ thể.

Khi xem hotspot, thử viết:

\[
\text{Total cost}\approx\text{Call count}\times
\text{Cost per call},
\]

nhưng nhớ đây là **ước lượng**: JIT, cache, dữ liệu và concurrency có thể khiến cost per call thay đổi.

## 11. Ví dụ Java 17: tìm và loại bỏ một danh sách trung gian

Để minh họa một thí nghiệm có thể kiểm tra, ta dùng dữ liệu tiến độ đã ở bộ nhớ, bỏ qua thời gian database và I/O.

### 11.1. Hợp đồng nghiệp vụ

Input là tập Enrollment hợp lệ, mỗi record có:

- **courseId**: định danh khóa học.
- **progress**: số nguyên từ 0 đến 100.
- **notes**: metadata lạnh, không cần cho thống kê này.

Output gồm:

- Số enrollment.
- Tổng progress.
- Số enrollment có progress **nhỏ hơn 40**.

Chỉ tính trên dữ liệu đầu vào được xem là bất biến trong suốt operation; không thay đổi trạng thái nguồn.

### 11.2. Chương trình có hai phương án

Tệp **ProgressDiagnosticsDemo.java**, dùng API có trong Java 17:

~~~java
import java.util.List;

public final class ProgressDiagnosticsDemo {
    public record Enrollment(int courseId, int progress, String notes) {}
    public record Summary(long count, long total, long behind) {
        public double average() {
            return count == 0 ? Double.NaN : (double) total / count;
        }
    }

    // Phương án đầu: tạo List tạm để đếm phần tử dưới ngưỡng.
    public static Summary withIntermediateList(List<Enrollment> rows) {
        List<Enrollment> behind = rows.stream()
            .filter(e -> e.progress() < 40)
            .toList();

        long total = rows.stream()
            .mapToLong(Enrollment::progress)
            .sum();

        return new Summary(rows.size(), total, behind.size());
    }

    // Phương án khác: cộng và đếm trong một lượt quét.
    public static Summary onePass(List<Enrollment> rows) {
        long total = 0L;
        long behind = 0L;

        for (Enrollment e : rows) {
            int p = e.progress();
            total += p;
            if (p < 40) {
                behind++;
            }
        }
        return new Summary(rows.size(), total, behind);
    }

    // Phương án SoA: dữ liệu tiến độ đã có sẵn trong int[].
    public static Summary fromPrimitiveColumn(int[] progress) {
        long total = 0L;
        long behind = 0L;

        for (int p : progress) {
            total += p;
            if (p < 40) {
                behind++;
            }
        }
        return new Summary(progress.length, total, behind);
    }

    public static void main(String[] args) {
        List<Enrollment> rows = List.of(
            new Enrollment(10, 0, "a"),
            new Enrollment(10, 20, "b"),
            new Enrollment(11, 39, "c"),
            new Enrollment(11, 40, "d"),
            new Enrollment(12, 100, "e")
        );

        int[] progress = {0, 20, 39, 40, 100};
        Summary baseline = withIntermediateList(rows);
        Summary fused = onePass(rows);
        Summary soa = fromPrimitiveColumn(progress);

        if (!baseline.equals(fused) || !fused.equals(soa)) {
            throw new AssertionError("Các phương án không tương đương");
        }
        if (baseline.count() != 5L ||
                baseline.total() != 199L ||
                baseline.behind() != 3L) {
            throw new AssertionError("Số liệu mẫu không đúng");
        }

        System.out.println(baseline);
        System.out.println("Average: " + baseline.average());
    }
}
~~~

Với **JDK 17**, người học có thể lưu file và chạy:

~~~text
javac ProgressDiagnosticsDemo.java
java ProgressDiagnosticsDemo
~~~

Kết quả logic mong đợi:

~~~text
Summary[count=5, total=199, behind=3]
Average: 39.8
~~~

Đây là ví dụ **kiểm chứng tính đúng**. Nó không phải benchmark tin cậy vì chạy bộ dữ liệu quá nhỏ và không có warmup/forks.

### 11.3. Giả thuyết cần profile

Nếu input có hàng triệu phần tử và đường đầu được lặp lại nhiều lần:

- **withIntermediateList** có thể tạo một List tạm giữ references tới các Enrollment phía dưới ngưỡng.
- Nó dùng hai terminal operations trên Stream, tức có thể quét dữ liệu nhiều lượt.
- **onePass** bỏ List trung gian và làm phép tổng/đếm trong một lượt.
- **fromPrimitiveColumn** tránh truy cập Enrollment object trong hot loop, nhưng **không bao gồm chi phí tạo int[] từ List**.

Không nên khẳng định phương án nào chắc chắn nhanh nhất trước khi đo. JIT có thể tối ưu Stream, List tạm có thể nhỏ, và cache có thể khiến chênh lệch khác dự đoán.

### 11.4. Profile dự kiến ở đâu?

Nếu sample/allocation profile xác nhận điều nghi ngờ, có thể thấy dấu vết:

~~~text
withIntermediateList()
  stream/filter/toList
  mapToLong/sum
~~~

hoặc những frame thư viện Java dưới các tên khác tùy JDK, JIT và profiler. Không bắt buộc công cụ hiển thị chính xác chuỗi method trên vì inlining và tối ưu hóa.

Để xác nhận:

1. Kiểm tra **số row và kết quả** của ba phương án.
2. Lấy CPU profile và allocation profile cho input đại diện.
3. Dùng **JMH** đo riêng hot kernel với data đã chuẩn bị, không đo bằng một lần main().
4. Đo thêm chuyển List → int[] nếu ứng dụng phải chuyển mỗi request.
5. Đo toàn pipeline từ nguồn dữ liệu đến output nếu quyết định áp dụng ở production.

### 11.5. Tách hai loại tối ưu

**Loại bỏ phép biến đổi không cần:** thay two-pass + temporary List bằng một pass vẫn dùng List<Enrollment>. Đây là thay đổi **luồng tính toán**.

**Thay đổi representation:** dùng int[] hay SoA thay danh sách object. Đây là thay đổi **bố trí dữ liệu** và có chi phí chuyển đổi, lifecycle, API compatibility.

Hai thay đổi nên được đo độc lập trước khi kết hợp, để biết lợi ích đến từ **giảm số lượt quét** hay **giảm indirection/memory traffic**.

## 12. Đọc allocation profile để tìm các biến đổi tạo rác

Allocation profile thường đặc biệt hữu ích khi pipeline dùng nhiều Stream, lambda, DTO, boxing, parser hoặc serializer.

### 12.1. Số object trên mỗi row

Giả sử mỗi row tạo:

~~~text
1 DTO
1 String trung gian
1 wrapper Integer
1 Node của collection
~~~

Với N row, số object được tạo có thể tỉ lệ **O(N)**. Nhưng đây là **mô hình minh họa**, không có nghĩa JVM luôn cấp phát đúng bốn object mỗi row: escape analysis, String handling, caching và các tối ưu có thể thay đổi thực tế.

Đo bằng allocation profiler và thống kê **allocated bytes/row hoặc B/op** theo đúng phạm vi công việc.

### 12.2. Boxing/unboxing trong đường nóng

~~~java
List<Integer> scores = new java.util.ArrayList<>();
for (int p : progress) {
    scores.add(p);
}
~~~

Đây là đường có thể phát sinh boxing và lưu nhiều references. Nhưng số cấp phát tùy giá trị, implementation và tối ưu. Một **int[]** có payload primitive và ít object per-element hơn, song cần giữ logic null/presence nếu dữ liệu cho phép thiếu.

Không kết luận từ allocation profile của **phép quét List đã dựng sẵn** rằng bước dựng List không tốn allocation. Ranh giới đo phải bao gồm phần muốn tìm.

### 12.3. Intermediate strings

Ví dụ:

~~~text
CSV input
  -> split row into Strings
  -> parse numeric field
  -> format same value as String
  -> parse again
  -> aggregate
~~~

Các đoạn split/format/parse lặp có thể tiêu CPU và cấp phát. Một canonical numeric representation ở ranh giới nạp có thể giúp giảm chuyển đổi.

Nhưng CSV parser production còn phải xử lý escaping/quote/encoding đúng; **không tự thay bằng String.indexOf thủ công thiếu kiểm tra để lấy vài nanosecond**.

### 12.4. Allocation hotspot khác retention hotspot

Một object được cấp phát nhiều nhưng sống rất ngắn có thể ít ảnh hưởng heap sau GC. Một cache giữ 50.000 object lâu có thể gây retained heap lớn dù allocation rate hiện tại thấp.

| Câu hỏi | Loại công cụ |
|---|---|
 Object nào được tạo nhiều? | Allocation profiler |
 Object nào còn sống và giữ ai? | Heap dump/heap analysis |
 GC có chiếm thời gian không? | GC logs, JFR GC events |
 Tiến trình dùng bao nhiêu native/RSS? | JVM/OS/native memory metrics |

Không dùng một bảng allocation để kết luận có memory leak; cần xét **retained objects và lifecycle**.

### 12.5. GC và pauses

Nếu GC chiếm đáng kể wall time, kiểm tra allocation sources và sự sống của các object. Có thể giảm trung gian, batch size hoặc giữ ít object lâu hơn, nhưng không nên thay GC flags trước khi biết workload.

Một profile với GC events giúp liên hệ:

~~~text
Batch lớn -> allocation spike -> GC pause -> p99 tăng
~~~

Đây là một giả thuyết cần xác minh bằng timeline, không phải nguyên nhân tự động của mọi pause.

## 13. Đọc hotspot để phân biệt sort, hash, parse và copy

Trong hệ thống dữ liệu, một số hình thái profiler thường gợi ý những câu hỏi khác nhau.

### 13.1. Hotspot ở sort/comparator

Nếu phần lớn CPU nằm ở comparator:

- Có gọi parse/regex/string normalization trong comparator không?
- Có tính lại sort key nhiều lần?
- Cần **full sort** hay chỉ top-k?
- Dữ liệu đã có order/index ở nguồn không?
- Comparator có đúng contract và total ordering không?

Ví dụ một sort so sánh thường có chi phí **O(N log N)**. Nếu chỉ cần top 20 trong một triệu phần tử, cấu trúc top-k hoặc truy vấn ORDER BY/LIMIT có thể giảm công việc, nhưng cần đo.

### 13.2. Hotspot ở HashMap/grouping

Nếu CPU ở hash/equals/put:

- Cardinality của key là bao nhiêu?
- Có đang tạo String key mới mỗi row không?
- Có thể mã hóa courseId thành số nguyên ổn định không?
- Có thể group theo dữ liệu đã sắp xếp/partition không?
- Có đang dùng một Map chia sẻ gây contention không?

Không tự đổi sang array index theo ID nếu ID có miền lớn hoặc sparse, vì có thể gây lãng phí bộ nhớ hay lỗi mapping.

### 13.3. Hotspot ở parse

Nếu parse chiếm nhiều CPU:

- Dữ liệu có thể đọc đúng kiểu ngay từ driver không?
- Có parse cùng field nhiều lần không?
- Có chính sách null/encoding/version rõ không?
- Input đang là JSON/CSV text có cần đổi sang binary/columnar hợp lý không?

Không vội đổi format toàn hệ thống khi chỉ một bước parse đang được gọi dư thừa.

### 13.4. Hotspot ở copy/arraycopy

Nếu profile thấy **System.arraycopy** hoặc đường copy:

- Có resize collection nhiều lần không?
- Có sao chép batch trước mỗi stage không?
- Có cần immutable snapshot thật hay chỉ một read-only view?
- Chuyển AoS → SoA một lần rồi tái sử dụng bao lâu?
- Có data race/ownership khiến bản sao là cần thiết không?

**Không xóa copy chỉ vì nó chiếm CPU** nếu copy là ranh giới tạo snapshot độc lập hoặc đảm bảo an toàn lifetime giữa hai thread.

### 13.5. Hotspot ở serialization

Nếu output rất lớn, serializer có thể chiếm CPU hoặc allocation nhiều hơn kernel. Cần xem:

- Có serialize trường không dùng không?
- Có trả toàn bộ kết quả khi client chỉ cần top-k?
- Có thể stream output theo batch không?
- Định dạng/encoding/compression có phù hợp?
- Network hoặc sink có phải bottleneck chính?

Thay vòng tính toán mà không thay số byte xuất ra có thể không cải thiện độ trễ.

### 13.6. Hotspot ở logger/metrics

Ghi log một dòng cho mỗi row trong hot loop có thể tạo chuỗi, khóa queue và I/O. Đưa log xuống mức tổng hợp theo batch thường đáng thử nếu hợp đồng audit cho phép.

Không tắt audit/security logging chỉ để benchmark trông nhanh; cần phân biệt log bắt buộc và log debug dư thừa.

## 14. CPU hotspot không đồng nghĩa nút thắt số học

Một vòng **for** có thể chiếm nhiều CPU samples dù chỉ thực hiện vài phép cộng. Điều giới hạn nó có thể là **truy cập bộ nhớ**, không phải số lượng phép tính.

### 14.1. Arithmetic intensity

Một cách suy luận là xem số phép toán hữu ích trên mỗi byte phải di chuyển giữa các mức bộ nhớ:

\[
I=\frac{\text{số phép toán hữu ích}}
        {\text{số byte được vận chuyển}}
\]

Một kernel chỉ cộng từng phần tử **float[]** lớn có thể có arithmetic intensity thấp. Nếu băng thông bộ nhớ đã bão hòa, thêm instruction SIMD hoặc nhiều threads không nhất thiết tăng throughput.

Đây là khung lập luận kiểu roofline, **không phải phép đo băng thông thực**. Cần xem actual data movement, cache levels, memory bandwidth và CPU counters từ công cụ thích hợp.

### 14.2. Cache miss và locality

~~~text
AoS object references:
  rows[] -> object A -> progress
         -> object B -> progress
         -> object C -> progress

SoA primitive:
  progress[] [p0 p1 p2 p3 p4 ...]
~~~

Một array primitive có thể giúp CPU đọc các giá trị liên tiếp. Một object graph rời rạc có thể làm tăng pointer chasing và cache misses. Nhưng:

- Một AoS dạng struct liên tục ở C/C++ không giống mảng object references trong Java 17.
- Nếu kernel đọc **hầu hết trường của từng record**, AoS có thể phù hợp.
- JVM/JIT và heap layout có thể thay đổi kết quả thực.
- Chuyển layout cũng tiêu CPU và bộ nhớ.

Chỉ profile ở input đại diện mới giúp xác định việc cải thiện locality có đáng đánh đổi.

### 14.3. Dấu hiệu có thể liên quan memory bandwidth

- Throughput quét mảng lớn ít tăng khi tăng threads.
- CPU sử dụng cao nhưng vòng chỉ có vài phép tính trên mỗi byte.
- Performance thay đổi mạnh theo kích thước working set.
- Hardware counters, khi có, cho thấy cache misses hoặc bandwidth cao.

**Không được kết luận memory-bound chỉ từ một CPU flame graph có phương thức rộng.** Flame graph cho biết nơi CPU đang thực thi; muốn xác định giới hạn phần cứng có thể cần công cụ như perf/hardware counters, thí nghiệm nhiều kích thước hoặc mô hình bandwidth.

### 14.4. Phép đổi layout cần được đo hai ranh giới

~~~text
Đường A: Object graph -> kernel object

Đường B: Object graph -> convert SoA -> kernel SoA
~~~

Nếu SoA được sử dụng hàng nghìn lần, chi phí chuyển đổi có thể được khấu hao. Nếu chỉ dùng một lần, conversion có thể lớn hơn phần CPU tiết kiệm khi quét.

Profile riêng **convert** và **kernel**, rồi đo **end-to-end**, không báo tốc độ kernel như thể bỏ qua chi phí chuyển dữ liệu.

### 14.5. Nguy cơ false sharing

Hai worker ghi hai biến khác nhau nhưng nằm trên cùng cache line có thể gây traffic đồng bộ cache giữa cores. Nếu profile cho thấy throughput suy giảm khi tăng threads, có thể kiểm tra false sharing bên cạnh lock contention.

Để chứng minh, cần cấu trúc dữ liệu và thí nghiệm được kiểm soát. Không thêm padding mọi nơi chỉ từ suy đoán.

## 15. Hot loops trong SoA, ECS và xử lý theo lô

### 15.1. SoA: xem cột nào thực sự được truy cập

Một SoA có:

~~~text
entityId[]     [id0 id1 id2 ...]
positionX[]    [x0  x1  x2  ...]
positionY[]    [y0  y1  y2  ...]
velocityX[]    [vx0 vx1 vx2 ...]
velocityY[]    [vy0 vy1 vy2 ...]
displayName[]  [s0  s1  s2  ...]
notes[]        [n0  n1  n2  ...]
~~~

MovementSystem chỉ đọc **positionX/Y** và **velocityX/Y**. Nếu profiler thấy nó còn:

- Deserialize displayName cho mỗi entity.
- Truy vấn notes theo ID trong inner loop.
- Tạo một DTO đầy đủ cho mỗi phần tử.

thì phép biến đổi **bố trí dữ liệu nóng/lạnh** hoặc **projection chỉ cột cần** đáng cân nhắc hơn tối ưu phép cộng.

### 15.2. Tính toán theo chunk

~~~text
Chunk 0 -> 4.096 entities -> process
Chunk 1 -> 4.096 entities -> process
Chunk 2 -> remaining entities -> process
~~~

Khi chọn chunk size, profile có thể cho thấy:

- Chunk quá nhỏ: overhead scheduler/function call hoặc queue lớn.
- Chunk quá lớn: cache pressure, latency và memory peak tăng.
- Số worker quá nhiều: contention hoặc memory bandwidth limit.

Không có một chunk size tối ưu cho mọi loại entity hoặc hardware. Dữ liệu và kernel thực tế quyết định.

### 15.3. ECS: truy ra thao tác ngoài system kernel

Trong Entity–Component–System, một profile có thể rộng ở:

~~~text
World.update()
  -> query matching archetypes
  -> gather chunks
  -> MovementSystem.processChunk()
  -> publish structural changes
~~~

Nếu **query matching archetypes** tốn nhiều CPU vì tái tính điều kiện mỗi frame, tối ưu vòng lặp processChunk có thể không giúp đáng kể.

Nếu **structural changes** tốn nhiều vì entity liên tục chuyển archetype, cần đo chi phí đổi component/move chunk, không chỉ kernel xử lý ổn định.

### 15.4. Mapping ID và generation

Một phép tối ưu có thể giữ địa chỉ/offset vật lý lâu để tránh lookup, nhưng khi entity di chuyển hoặc chunk tái sử dụng, offset cũ có thể sai.

**Không dùng performance profile làm lý do bỏ generation checks hoặc quyền sở hữu** nếu điều đó làm stale handle đọc dữ liệu khác. Trước khi chấp nhận cải tiến, phải giữ đúng ID mapping và vòng đời.

### 15.5. SIMD và số liệu hotspot

Một vòng lặp nhân/cộng trên dữ liệu liên tục có thể được JIT vector hóa trong một số điều kiện. Nhưng:

- Flame graph không tự chứng minh đang chạy instruction SIMD.
- Một vòng scalar có thể đã được JIT tối ưu rất tốt.
- Mask/tail xử lý phần dư có chi phí.
- Cache/memory bandwidth có thể chi phối sau khi tăng tốc toán học.

Để kiểm tra SIMD thực, cần công cụ hoặc phương pháp quan sát mã máy/counters phù hợp runtime và benchmark có controlled input. Trong kết luận phải phân biệt **giả thuyết vectorization** và **bằng chứng đã quan sát**.

### 15.6. Gộp phép biến đổi phải giữ hợp đồng

Trước khi fuse filter/map/group:

1. Kiểm tra order có quan trọng không.
2. Các stage có side effect không?
3. Validation có cần chạy trước khi xuất dữ liệu không?
4. Một stage có được dùng bởi consumer khác không?
5. Có semantics xử lý lỗi/partial success khác nhau không?

Một pipeline được fuse có thể nhanh hơn nhưng khó rollback nếu nó vừa tính vừa ghi side effect ra nguồn đích. Đừng đổi semantics để lấy score đẹp.

## 16. Khác biệt giữa nóng do thuật toán và nóng do biểu diễn

Một hotspot có thể là hậu quả của thuật toán với độ phức tạp chưa phù hợp, hoặc một layout khiến cùng thuật toán phải đọc quá nhiều byte.

### 16.1. Thuật toán O(N²)

~~~java
for (Enrollment a : rows) {
    for (Enrollment b : rows) {
        if (a.studentId().equals(b.studentId())) {
            // Xử lý các phần tử có cùng studentId.
        }
    }
}
~~~

Đoạn mã minh họa một phép so khớp mọi cặp. Với N lớn, số phép so có thể tăng bậc **O(N²)**.

Một index theo studentId, sort + group, hash join hoặc partition có thể giảm số cặp phải xét, tùy ràng buộc thứ tự và dữ liệu.

**Không bỏ qua độ phức tạp thuật toán để chỉ tối ưu cache locality trong inner loop.** Chuyển sang SoA không sửa được bản chất mọi cặp phải được so.

### 16.2. Thuật toán O(N) nhưng read amplification lớn

Một vòng quét N record có thể phải đọc nhiều metadata không cần dùng. SoA/hot-cold split có thể cải thiện băng thông và cache locality.

Nhưng để biết có lợi:

- Xem số field cần dùng.
- Đo working set và bytes touched.
- Profile CPU/cache nếu có công cụ.
- Tính chi phí chuẩn hóa, chuyển layout, cập nhật và snapshot.

### 16.3. Gọi dịch vụ trong vòng lặp

~~~text
for each enrollment:
    query student by ID
    query course by ID
    compute progress
~~~

Đây có thể là **N+1** hoặc tệ hơn về network/database round-trips. CPU profile tại Java có thể không trông đặc biệt nóng, nhưng wall time rất lớn.

Giải pháp có thể là projection SQL, join hợp lý, batch lookup, cache hoặc đọc đúng key set. Trước khi viết SIMD, hãy đo **số query và thời gian chờ I/O**.

### 16.4. Sort lại mỗi lần yêu cầu top-k

Nếu một API cần 20 học viên điểm cao nhất và luôn sort một triệu bản ghi tại ứng dụng, một index ORDER BY/LIMIT ở nguồn, top-k selection hoặc projection cập nhật theo sự kiện có thể giảm lượng công việc.

Tuy nhiên, thứ tự tie-break, snapshot và quyền đọc tenant phải giữ nguyên; không tối ưu bằng cách trả một top-k khác.

### 16.5. Bảng suy luận

| Bằng chứng profile | Giả thuyết đáng thử | Cần đo lại |
|---|---|---|
Inner loop chạy quá nhiều lần | Thuật toán sai độ phức tạp, N+1 | Call count, query count, wall time |
HashMap key creation nóng | Tạo key dư, cardinality cao | CPU, allocation B/row, correctness |
Primitive array scan chiếm CPU | Cache/bandwidth hoặc nhiều pass | N, bytes, counters, throughput |
Stream.toList allocation cao | Intermediate collection không cần | B/op, GC, kernel latency |
Sort/comparator nóng | Recompute sort key, full sort thay vì top-k | Result ordering, CPU, memory |
Network wait chiếm wall | N+1, payload lớn, slow sink | Round-trips, bytes, p95 |
Lock contention | Shared state/critical section | Blocked time, scaling, correctness |
GC pause trùng p99 | Object churn/retention | GC/JFR, allocation, heap live |

Đây là **ma trận giả thuyết**, không phải ánh xạ một-một chắc chắn. Mỗi thay đổi phải được kiểm chứng với dữ liệu cụ thể.

## 17. Phép đo đối chứng: trước và sau tối ưu

### 17.1. Chốt baseline

Giữ:

- Cùng commit source hoặc mô tả rõ diff.
- Cùng JDK/JVM flags.
- Cùng input size, phân phối và schema.
- Cùng số worker/threads và chính sách batch.
- Cùng database/network environment hoặc môi trường test tái lập.
- Cùng tiêu chí tính đúng output.

### 17.2. Chỉ thay một giả thuyết tại một thời điểm

Ví dụ, bước A chỉ bỏ List trung gian, vẫn giữ danh sách object.

Bước B tiếp theo mới chuyển primitive SoA.

Nếu vừa đổi layout, vừa thay thuật toán sort, vừa đổi Java version, vừa đổi số thread, profile sau không xác định được biến nào tạo khác biệt.

### 17.3. Dùng JMH đúng chỗ

**JMH** có thể giúp đo riêng một hot method Java với warmup, measurement iterations và nhiều JVM forks. Dùng JMH khi muốn kiểm tra chi phí vòng lặp/operation tương đối độc lập với I/O và hệ thống ngoài.

Nhưng:

- JMH measurement không tự gồm chi phí dựng dữ liệu trong **@Setup(Level.Trial)**.
- CPU cache/JIT ở microbenchmark có thể khác production.
- Một method xử lý cả batch có **ns/op** trên một batch, không phải trên một row.
- Nếu benchmark không dùng kết quả, JIT có thể tối ưu mất phép tính.

**Profile tìm nơi cần hỏi; JMH kiểm tra một cơ chế; end-to-end benchmark xác minh giá trị thực**. Ba bước có vai trò khác nhau.

### 17.4. Amdahl và giới hạn lợi ích

Giả sử kernel cần tối ưu chiếm **p = 20%** thời gian wall-clock của một pipeline tuần tự, và được tăng tốc **s = 2** lần.

Theo mô hình Amdahl:

\[
S_{\mathrm{total}}=
\frac{1}{(1-p)+p/s}
=\frac{1}{0{,}8+0{,}1}
\approx1{,}11.
\]

Trong các giả định đơn giản ấy, toàn pipeline chỉ nhanh hơn khoảng 11%, không phải 2 lần.

Tuy nhiên, trong hệ thống có nhiều pipeline stages chạy chồng lấp, multi-threading, queue và shared resource, công thức chỉ là khung suy luận. **Tỉ lệ CPU samples không tự bằng tỉ lệ wall-clock p trong Amdahl.**

### 17.5. Đo nhiều lần và diễn giải nhiễu

Với benchmark JVM, xem:

- Warmup đủ để JIT không còn drift rõ.
- Measurement iterations đủ lâu.
- Nhiều JVM forks cho microbenchmark.
- Score/error/units và độ biến thiên giữa các lần đo.
- CPU scaling, thermal, background work và container quota.

Một chênh lệch 1–2% với độ biến thiên lớn không đủ để tuyên bố thắng chắc chắn.

### 17.6. So số byte đã xử lý

Không chỉ đo “mất 100 ms”. Có thể báo:

~~~text
5.000.000 rows
140 MB input
140 MB output
CPU profile window: 60 s
End-to-end: 180 s
~~~

Các giá trị trên là **ví dụ ghi cấu trúc số liệu**, không phải phép đo của bài học. Băng thông thực/throughput phải tính từ dữ liệu thật và đúng mẫu số thời gian.

### 17.7. Quyết định dựa trên đường chậm nhất còn lại

Sau khi tối ưu parse, một hotspot khác như serialization có thể trở thành giới hạn mới. Chẩn đoán là quá trình **lặp lại**:

~~~text
Baseline -> Profile -> Hypothesis -> Change
     ^                                  |
     |                                  v
     +---- Correctness + New profile + Benchmark
~~~

Không tiếp tục tối ưu cùng một method nếu nó đã không còn là nút thắt hoặc lợi ích đầu-cuối đã giảm dưới chi phí bảo trì.

## 18. Đọc profile của ứng dụng đa luồng

### 18.1. Tổng mẫu của tiến trình khác mẫu của một worker

Một biểu đồ CPU cho toàn JVM có thể gộp nhiều threads. Nếu trong đó có:

~~~text
10 threads xử lý dữ liệu
2 threads làm network
GC threads
JIT compiler threads
other runtime threads
~~~

thì phải lọc theo thread group/stack để phân biệt đường xử lý nghiệp vụ với hoạt động runtime.

Một method rộng vì nhiều worker đều đang chạy nó có thể là **dấu hiệu hoạt động bình thường** khi CPU đã được dùng hết để xử lý hữu ích, không tự là lỗi.

### 18.2. Throughput và wall latency

Nếu tăng worker từ 2 lên 8:

- CPU samples tổng ở kernel có thể tăng.
- Throughput có thể tăng, giữ nguyên hoặc giảm.
- p95 wall latency của một request có thể tăng nếu contention/queue tăng.

Đừng kết luận chỉ từ số samples. So **rows/s, p95/p99, queue depth, CPU utilization và memory bandwidth**.

### 18.3. Shared mutable state

Một phép tính gom nhiều workers vào một **HashMap** chia sẻ chưa được đồng bộ đúng có thể có data race. Một cấu trúc dùng lock nhiều có thể đúng nhưng gây contention.

Các lựa chọn:

- Mỗi worker giữ accumulator riêng rồi reduce.
- Chia khóa theo partition/shard.
- Dùng concurrent container khi hợp đồng phù hợp.
- Thay đổi batch aggregation để giảm số lần lock.

Tuy nhiên, **reduce floating-point theo thứ tự khác** có thể đổi kết quả sai số. Cần kiểm tra tolerance hoặc dùng phép toán phù hợp.

### 18.4. Producer/consumer với bounded queue

Một pipeline:

~~~text
Reader -> bounded queue -> Workers -> Sink
~~~

có thể bị nghẽn ở bất kỳ stage nào. Hãy đo **service time mỗi stage** và **queue wait time** thay vì chỉ xem CPU flame graph.

Nếu reader đang blocked vì queue đầy, tăng tốc reader còn làm queue đầy nhanh hơn; cần tối ưu consumer/sink hoặc điều chỉnh concurrency.

### 18.5. Long GC pause và coordinated omission

Nếu một benchmark chỉ phát request mới sau khi request trước hoàn thành, nó có thể ghi nhận ít request hơn trong pha chậm và **đánh giá thấp phân bố độ trễ** so với tải độc lập theo lịch.

Vì vậy khi chẩn đoán p99 của service, cần hiểu cách load generator phát request và có bỏ sót khoảng thời gian hệ thống ngừng đáp ứng hay không. Profiling JVM không tự sửa được phương pháp đo latency đầu-cuối.

## 19. Chẩn đoán mà không làm hại hệ thống

Profile production có thể hữu ích vì dữ liệu và tải thật, nhưng cần cân nhắc an toàn vận hành.

### 19.1. Overhead profiling

Sampling interval thấp, thu nhiều events hoặc stack traces quá chi tiết có thể:

- Tăng CPU.
- Tăng allocation và dung lượng ghi JFR.
- Ảnh hưởng latency.
- Dẫn tới quá nhiều dữ liệu log/recording.

Trước khi tăng độ chi tiết, nên thử ở staging hoặc một instance/canary có tải đại diện, đo overhead và dùng recording hữu hạn.

### 19.2. Quyền riêng tư và bảo mật

Một recording có thể chứa:

- Tên class/method/stack.
- Đường dẫn hệ thống, tên thread.
- Exception messages, labels và event context.
- Thông tin từ các plugin/custom events.

Không đưa thẳng file ghi production lên dịch vụ chia sẻ công khai. Cần kiểm soát quyền đọc, thời hạn lưu, mã hóa và chính sách xóa theo quy định của tổ chức.

### 19.3. Không thao tác nguy hiểm để “làm sạch môi trường”

Không tắt logging bảo mật, không ngừng GC, không xóa OS cache trên production hoặc vô hiệu hóa kiểm tra dữ liệu chỉ để tạo số benchmark tốt hơn.

Nếu cần môi trường đo ít nhiễu, nên sử dụng **hệ thống test cô lập** thay vì bỏ các cơ chế bảo vệ trong production.

### 19.4. Thu thập đúng đoạn có sự cố

Một sự cố xảy ra vào lúc peak traffic không nhất thiết tái hiện vào đêm khuya. Khi cần profile:

- Ghi thời điểm, input size, version, traffic.
- Dùng bộ thu phù hợp ở cửa sổ có triệu chứng.
- Đối chiếu với metrics và traces.
- Chỉ suy kết luận trong phạm vi dữ liệu thực sự đã thu.

### 19.5. Tắt recording và cleanup

Đặt thời lượng, đường lưu và quota phù hợp. Đảm bảo recording dừng, dữ liệu được chuyển vào nơi lưu được phép và tài nguyên profiler được giải phóng. Một recording chạy vô thời hạn có thể tạo chi phí riêng không liên quan bug gốc.

## 20. Case study 1: CPU hotspot là hệ quả của parse lại dữ liệu

### 20.1. Triệu chứng

Một job nhận 3 triệu dòng CSV với các cột:

~~~text
enrollmentId,courseId,progressPercent,updatedAt
~~~

Job cần phân nhóm theo courseId và tính trung bình progressPercent. Tổng elapsed time tăng nhanh theo kích thước file; CPU utilization cao trong pha transform.

### 20.2. Bằng chứng giả định

Profile CPU cho thấy các đường nóng như:

~~~text
ReportJob.transform
  -> GroupingHelper.process
       -> parseCourseId
       -> parseProgress
       -> createKeyString
       -> HashMap.computeIfAbsent
~~~

Allocation profile cũng cho thấy nhiều String và wrapper tạm.

**Đây là ví dụ phân tích giả định**, không phải dữ liệu profiler thực. Tên frame cụ thể sẽ khác theo JDK và parser.

### 20.3. Phân tích nguyên nhân

Nhóm phát hiện:

- Một stage xác thực đã parse progress từ String.
- Stage lọc lại parse progress lần nữa.
- Stage grouping tạo String key mới từ courseId.
- Khi xuất báo cáo, một stage khác lại chuyển về String.

**Nguyên nhân có thể không nằm ở Integer.parseInt riêng lẻ** mà ở việc nhiều stage không chia sẻ một representation đã được chuẩn hóa.

### 20.4. Phương án cải tiến

~~~text
CSV parser
    |
    v
Validate + convert once
    |
    v
Canonical batch:
  courseIds[]     int[B]
  progresses[]    int[B]
  validMask       nếu cần nullable
    |
    v
Group/reduce -> output
~~~

Nếu có parser chuẩn xử lý CSV quote/escape, tiếp tục dùng parser ấy; không bỏ validation để nhanh.

### 20.5. Kiểm chứng

Trước/sau phải giữ:

- Cùng số dòng, bao gồm xử lý dòng lỗi.
- Cùng quy tắc null, encoding và định dạng courseId.
- Cùng tổng/count theo course.
- Cùng chính sách overflow của số nguyên.
- Cùng mức tiêu thụ RAM mục tiêu.

Đo lại:

- Số lần parse và CPU samples tương ứng.
- Allocated bytes/row.
- Wall time của pha transform và **toàn job**.
- Bộ nhớ peak, số batch và thời gian ghi output.

### 20.6. Khi cải tiến không đáng

Nếu CSV parse chỉ chiếm 5% tổng job và 80% elapsed là đọc object storage từ xa, cải thiện parse có thể ít tác động SLA. Khi đó nên ưu tiên tìm giới hạn I/O hoặc concurrency của dữ liệu nguồn.

## 21. Case study 2: flame graph nóng ở một hàm tổng hợp

### 21.1. Triệu chứng

API hiển thị dashboard theo tenant. Khi dữ liệu tăng từ 10 nghìn lên 10 triệu enrollment, p95 latency tăng mạnh.

CPU flame graph cho thấy nhánh:

~~~text
DashboardController.get()
  -> DashboardService.build()
       -> EnrollmentRepository.findAll()
       -> groupByCourse()
       -> sortRanking()
       -> serializeJson()
~~~

### 21.2. Ba câu hỏi cần tách

**Câu hỏi A – Đã đọc quá nhiều dữ liệu?**

Nếu cần tổng hợp theo course nhưng repository tải toàn bộ entity, có thể thử SQL projection/aggregate hoặc một analytical projection.

**Câu hỏi B – Có sort toàn bộ không cần thiết?**

Nếu UI chỉ hiển thị top 20, cân nhắc top-k hoặc index ORDER BY/LIMIT ở nguồn khi phù hợp.

**Câu hỏi C – Có tạo nhiều object không cần không?**

Nếu mỗi row thành một DTO rồi một Map rồi một ViewModel, allocation profile có thể cho biết chi phí của các bước biến đổi.

### 21.3. Một thay đổi nhỏ có thể lợi hơn viết SIMD

Nếu profiler cho thấy hầu hết CPU nằm ở **sortRanking()**, nhưng truy vấn cần đúng 20 kết quả và database đã có index phù hợp, thay cách truy xuất top-k có thể loại bỏ rất nhiều công việc trước khi tối ưu inner loop.

Tuy nhiên, việc đẩy sort vào database phải giữ:

- Phạm vi tenant và authorization.
- Tie-break order ổn định.
- Cùng logic lọc và null.
- Snapshot/freshness theo hợp đồng.

### 21.4. Kiểm tra lại profile

Sau thay đổi, nếu sortRanking biến mất khỏi flame graph nhưng p95 vẫn cao do **serializeJson**, profile mới giúp xác định nút thắt tiếp theo.

**Hotspot không cố định mãi.** Loại bỏ một đoạn tốn chi phí có thể làm đoạn khác chiếm phần trăm lớn hơn, dù thời gian tuyệt đối của nó không tăng.

## 22. Case study 3: throughput không tăng dù worker tính toán nhanh

### 22.1. Mô hình

~~~text
DB Reader -> Queue -> 8 Workers -> Queue -> Remote Sink
~~~

CPU profile cho thấy worker kernel tính toán sử dụng ít CPU. Wall elapsed time vẫn dài.

### 22.2. Bằng chứng cần thu

| Tầng | Chỉ số |
|---|---|
| Reader | Rows/s, thời gian fetch, DB query latency |
| Queue đầu | Depth, thời gian producer blocked |
| Workers | CPU time, service time per batch |
| Queue cuối | Depth, thời gian consumer blocked |
| Sink | Bytes/s, request latency, retry/error |

Giả sử queue cuối đầy liên tục, worker bị chặn khi publish, sink có throughput thấp. Điều đó gợi ý **sink là giới hạn tốc độ hiện tại**.

### 22.3. Vì sao thêm threads không giải quyết?

Nếu sink chỉ nhận 50 MB/s, nhiều workers hơn có thể làm:

- Queue đầy nhanh hơn.
- Tăng số buffer đang chờ.
- Tăng contention và peak memory.
- Không tăng throughput hoàn thành.

Các thay đổi đáng thử có thể là giảm byte output, batch writes phù hợp, cải thiện compression/transport, tăng năng lực sink hoặc điều tiết backpressure, tùy kiến trúc.

### 22.4. Quyền sở hữu vẫn quan trọng

Worker không được trả buffer về pool trước khi sink bất đồng bộ đã dùng xong nếu sink còn giữ tham chiếu tới bytes. Một tối ưu giảm copy quá sớm có thể tạo **use-after-return**, khiến dữ liệu hỏng.

Khi đo, phải giữ đúng lifecycle và checksum ở sink. Chương trình nhanh hơn vì ghi đè dữ liệu chưa gửi xong là **không hợp lệ**.

## 23. Hướng dẫn đọc một hồ sơ thực thi theo 12 bước

### Bước 1 – Xác định triệu chứng người dùng

Là p99 request, batch elapsed, memory peak, CPU cao hay throughput thấp? Đừng tự chọn CPU profiler nếu vấn đề chủ yếu là chờ remote API.

### Bước 2 – Xác định phạm vi

Ghi service build, JDK, host, tenant/test dataset, số row, thời gian xảy ra triệu chứng và pha cần xem.

### Bước 3 – Chọn đại lượng và công cụ

CPU samples cho hot computation; wall/off-CPU cho chờ; allocation cho object churn; JFR timeline cho GC/threads/events; hardware counters nếu nghi cache/bandwidth.

### Bước 4 – Lấy baseline trước khi bật profiler

Ghi latency, throughput, CPU, GC, heap/RSS, DB/network metrics. Những số liệu này giúp nhận biết profiler có làm biến dạng tải không.

### Bước 5 – Thu recording hữu hạn

Chọn thời gian đủ bao phủ triệu chứng, giảm rủi ro overhead và dữ liệu nhạy cảm. Đánh dấu khoảng startup/steady-state/batch.

### Bước 6 – Nhìn timeline trước

Xác định pha và thời điểm CPU/GC/I/O/lock tăng. Đừng chỉ mở một flame graph tổng rồi đoán.

### Bước 7 – Đi từ call tree đến leaf

Theo caller → callee, xem inclusive/self, nhận ra loop, parse, copy, sort, group, serialization và wait.

### Bước 8 – Kiểm tra số lượng công việc

Đếm row, byte, số lần gọi, số vòng quét, số query, cardinality và số batch. Một method rộng có thể do bị gọi quá nhiều, không do chi phí mỗi lần cao.

### Bước 9 – Viết giả thuyết có thể bị bác bỏ

Ví dụ:

> Vòng transform parse progress hai lần mỗi row, gây allocation và CPU tăng; parse một lần tại ranh giới nạp sẽ giảm B/row và elapsed của pha mà không đổi kết quả.

### Bước 10 – Thực hiện một thay đổi tối thiểu

Giữ semantics và các biến khác. Tránh thay thuật toán, layout, JDK và thread count cùng lúc.

### Bước 11 – Kiểm tra correctness và đo lại

So output, số row, null/0, thứ tự, permission, snapshot. Thu profile mới trong cùng workload, đồng thời đo end-to-end chứ không chỉ một method.

### Bước 12 – Quyết định và lưu bằng chứng

Ghi phương án được giữ/bỏ, mức cải thiện, khoảng biến thiên, chi phí bảo trì, rủi ro và điều kiện phải benchmark lại. Nếu chưa đủ bằng chứng, ghi rõ **chưa kết luận**.

## 24. Những kết luận sai thường gặp

### “Khung to nhất trong flame graph là đoạn code phải sửa trước”

Không nhất thiết. Nó có thể là caller với inclusive time lớn, một công việc hữu ích đang dùng CPU hoặc một nhánh không giới hạn wall latency.

### “40% samples nghĩa là 40% request latency”

Không. Mẫu CPU, mẫu wall-clock và latency request là những đại lượng khác nhau. Nhiều threads có thể làm các tỉ lệ khác nhau.

### “CPU thấp chứng minh mọi vòng lặp đã tối ưu”

Không. CPU thấp có thể do đang chờ I/O, lock hoặc queue. Một vòng lặp có thể vẫn kém, chỉ là nó không phải nút thắt ở thời điểm đó.

### “Allocation profiler cho biết memory leak”

Không trực tiếp. Allocation cho biết nơi tạo object; leak cần xem retention/lifecycle, heap dump hoặc native memory khi thích hợp.

### “Profile có ít samples ở method X nên X không bao giờ chậm”

Không. Có thể X rất ngắn, chỉ chậm trong request hiếm, không được lấy mẫu ở cửa sổ đó hoặc frame bị inline/gộp theo cách khác.

### “Màu đỏ trong flame graph luôn là lỗi”

Không. Quy tắc màu phụ thuộc công cụ; chiều rộng và đại lượng được đo mới quan trọng.

### “Flame graph là timeline”

Không phải với flame graph tổng hợp: trục ngang thường là sắp xếp các stack samples, không tự là trục thời gian. Dùng flame chart/timeline để xem trước-sau.

### “Nếu JFR không ghi allocation event thì không có allocation”

Không. Event có thể chưa bật, sampling bỏ sót hoặc không có trong khoảng ghi.

### “Thêm SIMD luôn giảm thời gian CPU”

Không. JIT có thể đã vector hóa, mask/tail có overhead và memory bandwidth có thể là giới hạn.

### “Giảm GC nghĩa là p99 chắc chắn giảm”

Không. Có thể đổi chi phí sang copy/parse hoặc tăng lock/queue wait. Phải đo latency đầu-cuối.

### “Một lần profiling production đủ chứng minh tối ưu”

Không. Cần baseline có cùng dữ liệu/tải, correctness, profile đối chứng, nhiều lần đo và điều kiện ghi rõ.

### “Không cần đếm số row nếu đã biết % CPU”

Sai. Input volume, số lượt quét và cardinality giúp biết hotspot đến từ **nhiều việc** hay **mỗi việc quá đắt**.

### “Xóa bước copy là luôn tốt”

Sai nếu copy duy trì snapshot, quyền sở hữu, thread safety hoặc khả năng giữ dữ liệu sau khi source buffer được tái sử dụng.

### “Sau khi tối ưu, % của method khác tăng tức method đó chậm đi”

Không nhất thiết. Nếu tổng mẫu CPU giảm, một method giữ nguyên thời gian tuyệt đối có thể chiếm tỉ lệ phần trăm lớn hơn.

### “Benchmark hot kernel chứng minh end-to-end nhanh tương ứng”

Không. Data conversion, DB, network, serialization, GC và concurrency có thể chi phối. Cần phép đo pipeline.

## 25. Checklist chẩn đoán trước khi thay vòng lặp

1. Triệu chứng là **wall latency, CPU, memory, GC hay I/O**?
2. Đã đo baseline với workload thật hoặc đại diện chưa?
3. Đã xác nhận output và bất biến dữ liệu chưa?
4. Profile đang là CPU, wall, allocation, lock hay hardware counters?
5. Sample interval/duration có đủ cho pha quan tâm không?
6. Có thể phân biệt startup, warmup và steady-state không?
7. Đã xem **timeline** trước khi đọc hotspot chưa?
8. **Inclusive vs self** có được hiểu đúng không?
9. Có gộp nhầm method của nhiều caller hay nhiều threads không?
10. Có xét JIT inlining hoặc missing native symbols không?
11. Vòng lặp có thực thi bao nhiêu lần, trên bao nhiêu row?
12. Có cùng một field bị parse/serialize nhiều lần không?
13. Có tạo List/DTO/wrapper trung gian không cần dùng không?
14. Có phải một phép **N+1**, nested loop hoặc sort không cần thiết không?
15. Có thể đẩy filter/aggregate xuống database khi hợp đồng cho phép không?
16. Có thể fuse nhiều lượt quét mà không đổi side effect hoặc thứ tự không?
17. Nếu nghi cache, đã thử nhiều working-set sizes chưa?
18. Có bằng chứng về memory bandwidth/cache ngoài CPU flame graph không?
19. Có tách chi phí **chuyển layout** khỏi kernel không?
20. Nếu song song, đã đo queue wait, lock và number of workers chưa?
21. Thay đổi có giữ null/0, schema và permissions không?
22. Ownership và vòng đời buffer có còn đúng không?
23. Có dùng profiler ở chế độ overhead phù hợp và recording được bảo vệ không?
24. Sau sửa đã profile lại và đo end-to-end chưa?
25. Chênh lệch có lớn hơn nhiễu và đáng chi phí bảo trì không?

## 26. Bài tập vận dụng

### Bài 1. CPU và wall khác nhau

Một job mất 20 giây wall time, trong đó một thread dùng khoảng 3 giây CPU và phần lớn thời gian còn lại chờ database.

**Câu hỏi:** Nên bắt đầu bằng CPU microbenchmark của phép cộng không?

**Gợi ý:** Chưa. Hãy xem DB latency, query count và wall/off-CPU timeline. Phép cộng có thể không chi phối.

### Bài 2. Nhiều threads, CPU time lớn hơn wall time

Bốn worker chạy song song trong 10 giây và mỗi worker dùng khoảng 8 giây CPU.

**Câu hỏi:** Tổng CPU time là bao nhiêu và có mâu thuẫn với wall 10 giây không?

**Đáp án:** Tổng khoảng 32 giây CPU time; không mâu thuẫn vì nhiều worker dùng các core trong cùng khoảng wall time.

### Bài 3. Flame graph có phải trục thời gian?

Một khung nằm bên phải khung khác trong flame graph tổng hợp.

**Câu hỏi:** Có thể kết luận nó chạy muộn hơn không?

**Đáp án:** Không. Với flame graph, chiều ngang thường mã hóa trọng số/cách xếp mẫu, không phải trục thời gian. Dùng timeline hoặc flame chart phù hợp.

### Bài 4. Inclusive và self

Method A chiếm 70% inclusive samples; B nằm trong A và chiếm 55% inclusive; C nằm trong B và chiếm 40% self.

**Câu hỏi:** Có thể cộng 70+55+40 thành 165% CPU không?

**Đáp án:** Không. Inclusive chồng lấn giữa ancestors/descendants.

### Bài 5. Sample count khác call count

Profiler lấy 1.000 stack samples, method parse xuất hiện trong 300 samples.

**Câu hỏi:** Method parse đã được gọi đúng 300 lần?

**Đáp án:** Không. Samples không phải invocations; method có thể được gọi nhiều hơn hoặc ít hơn theo thời lượng và cách sampling.

### Bài 6. Sampling miss

Một function chạy 2 microsecond nhưng chỉ được gọi ba lần trong một recording 60 giây. Nó không xuất hiện trong CPU samples.

**Câu hỏi:** Có chứng minh function đó không chạy?

**Đáp án:** Không. Hoạt động ngắn/hiếm có thể không được sampling bắt gặp.

### Bài 7. Chọn profiler

Một service CPU luôn 95% khi chạy batch, còn elapsed tăng theo N.

**Câu hỏi:** Loại profile nào nên xem trước?

**Gợi ý:** CPU samples/call stacks, kết hợp throughput và profiler allocation nếu nghi object churn.

### Bài 8. Chờ network

CPU service thấp nhưng p95 latency cao; phần lớn request đợi HTTP downstream.

**Câu hỏi:** Vì sao một CPU flame graph thuần có thể gây hiểu nhầm?

**Gợi ý:** Thời gian off-CPU chờ I/O không xuất hiện như CPU busy. Cần wall/trace/downstream latency.

### Bài 9. Hotspot parse lặp

Một pipeline parse cùng progress string ba lần ở validate, filter và aggregate.

**Câu hỏi:** Thay đổi DOP nào đáng thử?

**Gợi ý:** Parse và validate một lần tại ranh giới, giữ canonical progress kiểu số trong batch.

### Bài 10. Intermediate list

Một job tạo List để giữ mọi phần tử progress dưới 40, nhưng chỉ cần **đếm** chúng.

**Câu hỏi:** Có thể thay bằng thao tác gì?

**Gợi ý:** Cộng bộ đếm trong một lượt quét; giữ kết quả và null semantics không đổi.

### Bài 11. Đếm đúng dữ liệu mẫu

Input progress: 0, 20, 39, 40, 100.

**Câu hỏi:** Count, total và behindCount nếu behind là progress nhỏ hơn 40?

**Đáp án:** Count = 5; total = 199; behindCount = 3.

### Bài 12. SoA vs AoS

Phép toán chỉ cộng progress, trong khi mỗi object chứa cả notes dài và displayName.

**Câu hỏi:** Giả thuyết layout nào đáng đo?

**Gợi ý:** Một primitive progress[] có thể cải thiện locality và giảm indirection; phải đo conversion và end-to-end.

### Bài 13. Chi phí chuyển layout

Kernel SoA nhanh hơn hai lần nhưng mỗi request cần chuyển toàn bộ List object sang mảng rồi chỉ quét một lần.

**Câu hỏi:** Đã đủ cơ sở áp dụng SoA chưa?

**Đáp án:** Chưa. Cần đo chuyển đổi + kernel + đầu ra, với cùng dữ liệu và đúng vòng đời.

### Bài 14. Sort comparator nóng

Một comparator parse cùng timestamp String trong mọi lần so sánh.

**Câu hỏi:** Có thể cải thiện ở đâu?

**Gợi ý:** Parse sort key một lần, lưu giá trị chuẩn trước sort; kiểm tra thứ tự, timezone và việc duy trì dữ liệu.

### Bài 15. Sort đầy đủ hay top-k

Màn hình cần top 10 trong 2 triệu row; hệ thống sort mọi row.

**Câu hỏi:** Những lựa chọn nào đáng thử?

**Gợi ý:** Top-k selection/heap hoặc ORDER BY/LIMIT với index phù hợp ở nguồn; giữ tie-break và snapshot.

### Bài 16. HashMap hotspot

Mỗi row tạo một String mới để nhóm theo courseId vốn là int.

**Câu hỏi:** Nên kiểm tra giả thuyết gì?

**Gợi ý:** Dùng courseId canonical làm key khi miền và semantics cho phép, đo allocated bytes/row và CPU hash/equals.

### Bài 17. N+1

Đọc một triệu enrollment rồi lookup course title riêng cho mỗi row.

**Câu hỏi:** Vì sao CPU flame graph có thể không bộc lộ nút thắt?

**Gợi ý:** Có thể tốn wall time đợi DB. Đo query count, round-trips; xem join/projection/batch lookup.

### Bài 18. GC và allocation

Allocation profiler cho thấy 10 GB dữ liệu tạm được cấp trong một job nhưng GC pause chỉ chiếm 1% wall time.

**Câu hỏi:** Có thể kết luận giảm allocation sẽ làm job nhanh đáng kể không?

**Gợi ý:** Không chắc. CPU allocation và memory bandwidth có thể quan trọng nhưng cần đo đầu-cuối; GC chưa rõ là nút thắt chính.

### Bài 19. Heap retention khác allocation

Một cache giữ nhiều object sau khi job kết thúc nhưng allocation rate hiện tại thấp.

**Câu hỏi:** Nên xem thêm gì?

**Gợi ý:** Live heap/retained graph, reference chain và lifecycle. Allocation rate hiện tại không tự giải thích retention.

### Bài 20. CPU % sau tối ưu

Trước cải tiến, parse chiếm 40% CPU samples. Sau cải tiến parse giảm mạnh; serialize tăng từ 20% lên 35% samples.

**Câu hỏi:** Có chắc serialize đã chậm hơn về thời gian tuyệt đối không?

**Đáp án:** Không. Tỉ lệ có thể tăng vì tổng CPU/đoạn parse giảm. Cần xem thời gian tuyệt đối và throughput.

### Bài 21. Amdahl

Một kernel chiếm 25% wall time của pipeline tuần tự; làm nó nhanh gấp hai.

**Câu hỏi:** Tăng tốc toàn bộ theo Amdahl là bao nhiêu?

**Đáp án:** \(1/(0{,}75+0{,}25/2)=1/0{,}875\approx1{,}143\) lần, trong giả định các phần khác không đổi.

### Bài 22. Chunk quá nhỏ

Một system ECS chạy 8 triệu entity bằng chunks 4 phần tử; CPU profile nóng ở scheduler/task creation.

**Câu hỏi:** Giả thuyết gì cần thử?

**Gợi ý:** Chunk quá nhỏ tăng overhead. Tăng chunk size có kiểm soát, giữ cùng entity work và đo throughput/cache.

### Bài 23. Worker blocked

Queue output luôn đầy, worker chờ sink; CPU profile của kernel rất nhỏ.

**Câu hỏi:** Có nên tăng số worker không?

**Gợi ý:** Không mặc định. Cần đo throughput sink, queue wait, memory/backpressure; tăng worker có thể chỉ làm backlog tăng.

### Bài 24. False sharing

Hai workers cập nhật hai counters khác nhau nhưng throughput giảm khi tăng threads.

**Câu hỏi:** Cần kiểm tra những nguyên nhân nào?

**Gợi ý:** Lock contention, false sharing/cache coherence, CPU quota và bandwidth, không chỉ một giả thuyết.

### Bài 25. Profile production

Một thành viên muốn ghi JFR mọi event ở tần suất cao trong 24 giờ và chia file công khai để hỏi lỗi.

**Câu hỏi:** Có vấn đề gì?

**Gợi ý:** Overhead, dung lượng, latency, thông tin nhạy cảm và quyền truy cập. Dùng recording hữu hạn, policy lưu trữ và lựa chọn event phù hợp.

### Bài 26. Reproduction

Benchmark mới dùng dataset chỉ 100 row; production có 50 triệu row.

**Câu hỏi:** Vì sao kết luận về locality còn yếu?

**Gợi ý:** Working set, cache hierarchy, bandwidth và phân phối branch khác; cần nhiều N đại diện.

### Bài 27. Thread state

Một thread hiện RUNNABLE tại thời điểm thread dump được thu.

**Câu hỏi:** Có thể kết luận nó đã dùng 100% CPU suốt 60 giây trước đó không?

**Đáp án:** Không. Thread dump là một thời điểm và state không trực tiếp đo CPU utilization kéo dài.

### Bài 28. Kế hoạch đối chứng

Bạn thay **withIntermediateList** bằng **onePass** trong ví dụ Java 17.

**Câu hỏi:** Những bằng chứng tối thiểu trước khi chấp nhận?

**Gợi ý:** Cùng output cho các case 0, 39, 40, 100 và tập rỗng; cùng input N; JMH/warmup nhiều lượt cho kernel; allocation profile; end-to-end elapsed; ghi kết quả và độ biến thiên.

### Bài 29. JFR không có mẫu

File JFR có rất nhiều GC events nhưng không có **jdk.ExecutionSample**.

**Câu hỏi:** Có chứng minh JVM chưa từng chạy code ứng dụng không?

**Đáp án:** Không. Cần kiểm tra event settings, duration, workload, JDK và việc sampling có được bật/thu mẫu không.

### Bài 30. Tách hai tối ưu

Nhóm cùng lúc bỏ intermediate List, chuyển sang int[], tăng threads từ 2 lên 8 và nâng JDK.

**Câu hỏi:** Có thể nói bước chuyển int[] đem lại toàn bộ lợi ích không?

**Gợi ý:** Không. Cần đối chứng theo từng thay đổi hoặc một thiết kế thí nghiệm có thể tách tác động.

### Bài 31. Quyền sở hữu buffer

Reader gửi một batch SoA cho worker rồi reset mảng để đọc batch kế tiếp; worker chưa xử lý xong.

**Câu hỏi:** Tại sao đây không phải tối ưu bộ nhớ hợp lệ?

**Gợi ý:** Vi phạm ownership/use-after-return; worker có thể đọc dữ liệu đã bị ghi đè. Cần chờ completion hoặc chuyển/copy quyền sử dụng theo giao thức.

### Bài 32. Đọc đúng mẫu số

Một CPU profiler cho thấy **decode** chiếm 25% CPU samples, trong khi đo đầu-cuối cho biết CPU chỉ hoạt động 20% wall time của job. Một người khẳng định decode chiếm 25% wall time.

**Câu hỏi:** Kết luận này có hợp lệ không?

**Gợi ý:** Không. Tỉ lệ CPU samples không tự bằng tỉ lệ wall time. Cần xác định CPU time của thread/process, concurrency và đoạn chờ trước khi quy đổi.

## 27. Thực hành tổng hợp: điều tra một pipeline tiến độ chậm

### 27.1. Bối cảnh

Một job xử lý N enrollment có các bước:

~~~text
Source:
  SQL query / CSV file
        |
        v
Decode to Enrollment records
        |
        v
Filter behind-threshold records
        |
        v
Aggregate count and total
        |
        v
Serialize results and write sink
~~~

Nhóm nghi ngờ **filter + aggregate** tốn CPU. Nhiệm vụ của bạn là chứng minh hoặc bác bỏ giả thuyết bằng phương pháp chẩn đoán, không bắt đầu bằng tối ưu code.

### 27.2. Xây workload

Chuẩn bị ít nhất ba kích thước dữ liệu đại diện, ví dụ:

~~~text
N = 10.000
N = 1.000.000
N = 10.000.000
~~~

Tùy RAM/máy thực hành, có thể giảm N lớn. Ghi cách tạo dữ liệu, phần trăm dưới ngưỡng 40, số course khác nhau và độ lớn metadata lạnh.

Phân biệt:

- Dữ liệu đã ở RAM.
- Dữ liệu cần nạp từ SQL.
- Dữ liệu đọc từ file text.

Các trường hợp này có bottleneck khác nhau.

### 27.3. Chạy baseline không profiler

Thu:

| Chỉ số | Giá trị tự đo |
|---|---|
| Rows và input bytes | ... |
| Output checksum/count | ... |
| End-to-end wall time | ... |
| CPU usage | ... |
| Heap, allocation và GC | ... |
| Query count/network nếu có | ... |
| Batch size, worker count | ... |

Không điền số liệu giả định như thể đã đo thật.

### 27.4. Thu CPU và allocation profile

Với Java 17/JFR:

~~~text
java -XX:StartFlightRecording=filename=progress-job.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Hoặc attach vào JVM với quyền và cấu hình phù hợp rồi ghi một khoảng chứa pha transform. Mở recording bằng JMC hoặc công cụ phù hợp để:

1. Lọc **transform phase**.
2. Ghi top CPU stacks.
3. Ghi top allocation paths khi có data.
4. Quan sát GC và wall/CPU behavior.
5. So số row xử lý với số lượt parse/group/sort thực tế nếu đo được.

### 27.5. Đặt hai giả thuyết đối nghịch

**H1:** intermediate list và quét nhiều lượt gây CPU/allocation đáng kể. Thay bằng một pass làm giảm wall time của transform và allocation mà không đổi output.

**H2:** phần lớn wall time nằm ở load/sink; tối ưu kernel không đủ cải thiện end-to-end SLA.

Một thí nghiệm tốt có thể cho thấy cả H1 và H2 cùng có phần đúng: kernel nhanh hơn, nhưng tổng job cải thiện ít.

### 27.6. Thử một thay đổi mỗi lần

Đầu tiên dùng cùng List<Enrollment> và đổi:

~~~text
withIntermediateList -> onePass
~~~

Sau đó, nếu profile cho thấy kernel quét object là đáng kể, thử:

~~~text
onePass trên List<Enrollment>
  so với
fromPrimitiveColumn trên int[]
~~~

**Không gộp chi phí chuyển đổi** khi đang muốn cô lập tốc độ quét; nhưng phải đo thêm đường conversion + kernel nếu ứng dụng cần chuyển mỗi lần.

### 27.7. Kiểm thử correctness

Tối thiểu cần:

- Tập rỗng, N=1, N=B−1, B và B+1.
- Progress bằng 0, 39, 40, 100.
- Nhiều course và nhiều tenant nếu pipeline lọc theo tenant.
- Null và dữ liệu lỗi theo schema.
- Row count, total, behind count, checksum.
- Snapshot và kết quả khi nguồn thay đổi, nếu áp dụng.
- Ownership và việc không đọc batch đã bị tái sử dụng.

### 27.8. So số liệu trước/sau

| Chỉ số | Baseline | One-pass | SoA đã chuẩn bị | SoA end-to-end |
|---|---|---|---|---|
| Output correctness | ... | ... | ... | ... |
| CPU samples ở filter/group | ... | ... | ... | ... |
| Allocated B/row | ... | ... | ... | ... |
| Kernel time | ... | ... | ... | ... |
| Conversion time | Không áp dụng | Không áp dụng | Ngoài phạm vi | Có |
| Total wall time | ... | ... | ... | ... |
| Peak memory | ... | ... | ... | ... |

Điền số liệu tự thu, ghi đơn vị và cùng điều kiện đo. Với cột SoA đã chuẩn bị, phải ghi rõ nó **không phản ánh conversion**.

### 27.9. Kết luận có điều kiện

Kết luận cuối cần trả lời:

- Hotspot chính theo CPU là gì? Có trùng wall bottleneck không?
- Thay đổi đã loại bỏ bao nhiêu **công việc thực**, chứ không chỉ đổi code?
- Đã giữ đúng output và dữ liệu lịch sử chưa?
- Chi phí chuyển đổi, cấp phát và quản lý vòng đời có đáng không?
- Có cải thiện đáng kể trên workload đại diện không?
- Khi nào benchmark cần chạy lại (JDK, input size, schema, hardware, worker count)?

**Một thí nghiệm không tìm ra lợi ích cũng có giá trị:** nó ngăn triển khai một tối ưu phức tạp không giải quyết vấn đề thực tế.

## Tổng kết

**Đọc hồ sơ thực thi để tìm vòng lặp và phép biến đổi tốn chi phí** bắt đầu từ việc xác định **đại lượng đúng**. CPU profile cho biết CPU thường thực thi ở đâu; wall-clock và các phép đo chờ giải thích độ trễ; allocation/GC profile giúp tìm object trung gian và áp lực bộ nhớ. **Flame graph** cho thấy phân bố stack samples, **call tree** cho biết quan hệ gọi, còn **timeline** chỉ ra thời điểm và pha tốn tài nguyên. Không đồng nhất **self với inclusive**, samples với invocations, CPU percentage với wall-time percentage hoặc flame graph với biểu đồ thời gian.

Khi tìm thấy hot path, hãy truy từ caller đến vòng lặp và **đếm công việc**: số row, số lượt quét, số phép parse, object tạm, sort, hash, copy và I/O. Một phép biến đổi thừa hoặc một thuật toán không phù hợp thường đáng xem xét trước khi tối ưu từng instruction. Đồng thời, việc loại bỏ copy, chuyển sang SoA/ECS hoặc tăng batch size chỉ hợp lệ khi giữ đúng **schema, ID mapping, null semantics, thread safety, ownership và kết quả đầu ra**.

Trong **DATA_ORIENTED_PROGRAMMING**, cách tối ưu đáng tin cậy là **baseline → profile → giả thuyết cụ thể → thay đổi tối thiểu → kiểm thử correctness → đo lại cả kernel và pipeline**. Dùng JFR/JMC và sampling profiler có kỷ luật, dùng JMH để kiểm tra giả thuyết hẹp về hot loop, đo end-to-end để chứng minh lợi ích vận hành. **Không tối ưu theo cảm giác hoặc màu sắc biểu đồ; tối ưu đúng nơi dữ liệu và phép xử lý đang tạo chi phí, rồi giữ lại thay đổi khi bằng chứng thực tế ủng hộ.**
