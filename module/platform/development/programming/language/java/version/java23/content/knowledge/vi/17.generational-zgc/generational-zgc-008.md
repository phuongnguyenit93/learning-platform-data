# Đọc GC log và đánh giá độ trễ, thông lượng, bộ nhớ

Đánh giá Generational ZGC cần kết hợp **GC log**, số liệu của ứng dụng và thông tin bộ nhớ của tiến trình. GC log cho biết chu kỳ thu gom, các pha dừng ứng dụng, pha chạy đồng thời và tình trạng heap. Nó không tự cho biết người dùng đang chịu độ trễ bao nhiêu hoặc hệ thống xử lý được bao nhiêu request mỗi giây. Muốn kết luận đúng, cần đối chiếu sự kiện GC với latency, throughput, allocation rate, heap headroom và bộ nhớ của tiến trình.

Bài này dùng JDK 27 làm mốc hiện hành. Generational ZGC được đưa vào từ JDK 21, trở thành chế độ mặc định của ZGC trong JDK 23 và là chế độ duy nhất từ JDK 24 sau khi non-generational mode bị loại bỏ. Trên JDK 27, chỉ cần cấu hình **-XX:+UseZGC**; không dùng các tùy chọn **-XX:+ZGenerational** hoặc **-XX:-ZGenerational** trong hướng dẫn mới.

## 1. Hiểu Generational ZGC trước khi đọc log

ZGC là garbage collector đồng thời, hướng tới độ trễ thấp. Phần lớn công việc tốn thời gian được thực hiện khi application threads vẫn chạy; một số pha ngắn vẫn cần dừng ứng dụng để thiết lập hoặc hoàn tất trạng thái an toàn. Do đó, ZGC giảm thời gian pause đáng kể nhưng không có nghĩa là không có pause hoặc mọi request đều có latency thấp.

Generational ZGC chia heap thành hai thế hệ:

- **Young generation:** nơi phần lớn object mới được cấp phát. Các object ngắn hạn thường được thu hồi tại đây.
- **Old generation:** giữ các object sống lâu hơn. Việc thu hồi thế hệ này được tổ chức riêng, tránh phải quét toàn bộ dữ liệu sống lâu trong mọi lần xử lý object mới.

Cách chia thế hệ tận dụng *weak generational hypothesis*: phần lớn object trong ứng dụng tồn tại trong thời gian ngắn. Young generation có thể được thu gom thường xuyên; old generation cần được thu gom theo nhịp phù hợp với tốc độ tích lũy object sống lâu.

### Mốc phiên bản cần nhớ

| JDK | Trạng thái của ZGC |
|---|---|
| JDK 21 | Generational ZGC được giới thiệu theo JEP 439 |
| JDK 23 | Generational mode trở thành mặc định theo JEP 474; non-generational mode bị deprecate |
| JDK 24 | Non-generational mode bị loại bỏ theo JEP 490 |
| JDK 27 | Chỉ còn Generational ZGC; bật bằng **-XX:+UseZGC** |

Không tiếp tục dùng ví dụ JDK 21–23 bật **-XX:+ZGenerational** hoặc quay về non-generational bằng **-XX:-ZGenerational**. Các hướng dẫn đó đã lỗi thời trên JDK hiện hành.

### ZGC thích ứng với workload

ZGC tự điều chỉnh kích thước các thế hệ, số GC threads và ngưỡng tenuring theo hoạt động của ứng dụng. Oracle khuyến nghị bắt đầu bằng cấu hình đơn giản và quan tâm trước hết tới kích thước heap tối đa **-Xmx**. Không nên bắt đầu bằng việc ép kích thước young/old hoặc đặt hàng loạt cờ nội bộ khi chưa có dữ liệu cho thấy vấn đề nằm ở đó.

## 2. Bật GC log bằng Unified Logging

Từ các JDK hiện đại, GC logging sử dụng **Unified JVM Logging** thông qua tùy chọn **-Xlog**. Một cấu hình khởi đầu có thể dùng trên JDK 27:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g ^
  -Xlog:gc*=info,safepoint*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar application.jar
~~~

Ví dụ dùng cú pháp xuống dòng của Windows Command Prompt. Trong PowerShell hoặc shell Unix, có thể viết lệnh trên một dòng hoặc dùng ký tự nối dòng tương ứng.

Ý nghĩa các phần:

- **-XX:+UseZGC:** chọn ZGC; trên JDK 24+ đây là Generational ZGC.
- **-Xms4g:** kích thước heap ban đầu.
- **-Xmx8g:** giới hạn heap tối đa.
- **gc*=info:** ghi các log ở mức info có tag set chứa gc, bao gồm các tag con như gc+heap hoặc gc+phases.
- **safepoint*=info:** ghi thêm sự kiện safepoint để đối chiếu các khoảng dừng JVM.
- **file=gc.log:** ghi ra file.
- **time,uptime,level,tags:** thêm thời gian thực, thời gian từ lúc JVM khởi động, log level và tag.
- **filecount=5,filesize=20M:** xoay vòng file log, giữ tối đa năm file mục tiêu khoảng 20 MB mỗi file.

Nếu cần điều tra chi tiết các pha, có thể tăng log level:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g ^
  -Xlog:gc*=debug,safepoint*=info:file=gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar application.jar
~~~

Mức debug tạo nhiều dữ liệu hơn. Chỉ bật trong khoảng điều tra có mục tiêu, theo dõi dung lượng log và overhead ghi log. Trước khi dùng tag chuyên sâu, có thể kiểm tra tag và level được build JDK hỗ trợ bằng:

~~~shell
java -Xlog:help
~~~

Không dùng các cờ GC logging cũ như **-XX:+PrintGCDetails**, **-XX:+PrintGC** hoặc **-Xloggc:** cho cấu hình mới. Hãy dùng **-Xlog:gc**, **-Xlog:gc*** và các tag phù hợp.

## 3. Nhận diện cấu trúc một chu kỳ trong log

Unified Logging thường hiển thị mỗi chu kỳ với một GC ID. Những dòng có cùng **GC(n)** thuộc cùng chu kỳ hoặc cùng nhóm công việc của chu kỳ đó. Các tag cho biết loại thông tin:

| Tag thường gặp | Thông tin cần tìm |
|---|---|
| gc | Bắt đầu/kết thúc chu kỳ, nguyên nhân khởi chạy và tổng quan |
| gc+init | Cấu hình ban đầu của collector, heap và số worker |
| gc+phases | Thời lượng các pha dừng và pha đồng thời |
| gc+heap | Thông tin dung lượng và mức sử dụng heap |
| gc+stats | Thống kê tổng hợp sau chu kỳ, tùy mức log |
| safepoint | Thời điểm và thời lượng JVM dừng tại safepoint |

Một đoạn log minh họa về hình dạng, không phải output cố định cho mọi bản JDK:

~~~text
[uptime][info][gc] GC(17) Garbage Collection (cause)
[uptime][info][gc,phases] GC(17) Pause Mark Start ...
[uptime][info][gc,phases] GC(17) Concurrent Mark ...
[uptime][info][gc,phases] GC(17) Pause Mark End ...
[uptime][info][gc,phases] GC(17) Concurrent ...
[uptime][info][gc,phases] GC(17) Pause Relocate Start ...
[uptime][info][gc,phases] GC(17) Concurrent Relocate ...
~~~

Tên pha, số dòng, tag và thông tin được in ra phụ thuộc loại chu kỳ, mức log và phiên bản build. Hãy đọc log thực tế từ đúng JDK đang chạy, không viết parser dựa trên giả định mọi chu kỳ đều có cùng số dòng hoặc cùng thứ tự tên pha.

Cách đọc cơ bản:

1. Tìm dòng mở đầu GC(n) để xác định chu kỳ và nguyên nhân.
2. Gom các dòng cùng GC ID để xem toàn bộ chu kỳ.
3. Tách các pha có chữ Pause khỏi các pha Concurrent.
4. Đối chiếu thời điểm bắt đầu/kết thúc với safepoint và latency ứng dụng.
5. Đọc thông tin heap trước/sau chu kỳ và thống kê tổng hợp để hiểu khả năng thu hồi.
6. Nếu log phân biệt Young và Old, so sánh riêng nhịp và chi phí của từng thế hệ.

**Không cộng thời lượng của tất cả pha rồi coi đó là thời gian ứng dụng bị dừng.** Pha concurrent chạy trong lúc application threads vẫn hoạt động; nó có thể tiêu thụ CPU nhưng không tương đương một stop-the-world pause.

## 4. Đánh giá độ trễ (latency)

ZGC được chọn thường vì yêu cầu độ trễ thấp. Vì vậy, phải đo độ trễ ở cấp ứng dụng cùng lúc với GC pause.

### Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Nguồn đo |
|---|---|---|
| GC pause p50/p95/p99/max | Phân bố thời lượng các pha dừng ứng dụng | GC log hoặc JFR |
| Tổng pause time | Tổng thời gian dừng trong một cửa sổ đo | GC log/JFR |
| Pause ratio | Tổng pause chia cho thời gian quan sát | Tính từ log |
| Request latency p50/p95/p99/p99.9 | Độ trễ thực tế mà client nhận được | APM, metrics hoặc load test |
| Timeout/error rate | Request bị timeout hoặc thất bại | Metrics ứng dụng |
| Allocation stall | Thời gian thread phải chờ do chưa có bộ nhớ cấp phát | GC log/JFR, tùy sự kiện được ghi |

Ví dụ, một dịch vụ có thể có GC pause rất ngắn nhưng p99 request latency vẫn cao do:

- Pha concurrent GC cạnh tranh CPU với application threads.
- CPU container bị giới hạn hoặc bị tiến trình khác chiếm dụng.
- Request chờ database, network, lock hoặc executor.
- Tốc độ cấp phát tăng đột biến khiến heap headroom không đủ.
- Một thread phải đợi cấp phát khi GC chưa thu hồi đủ bộ nhớ.

Vì thế, **GC pause thấp không đồng nghĩa p99 request latency thấp**. Hãy dùng cùng một time window để đối chiếu GC events với histogram latency, CPU usage, thread states và thời điểm phát sinh timeout.

### Tính pause ratio

Nếu trong một cửa sổ quan sát 10 phút, tổng thời gian các pha stop-the-world là 120 ms:

**Pause ratio = 120 ms / 600.000 ms × 100% = 0,02%**

Con số này cho biết tỷ lệ thời gian dừng do các pha đã tính. Nó không phải phần trăm latency được cải thiện, cũng không phản ánh thời gian concurrent GC tiêu thụ CPU.

Đối với hệ thống yêu cầu latency chặt, cần đặt ngưỡng cho p99/p99.9 của request và pause distribution riêng. Không dùng giá trị trung bình để che các đỉnh độ trễ hiếm nhưng gây ảnh hưởng lớn.

## 5. Đánh giá thông lượng (throughput)

Thông lượng GC theo nghĩa truyền thống là tỷ lệ thời gian ứng dụng không dành cho GC trong một khoảng dài. Với hệ thống thực tế, chỉ số quan trọng hơn thường là số công việc hoàn tất trên một đơn vị thời gian:

- Request/second hoặc transaction/second.
- Số batch hoàn tất mỗi phút.
- CPU time trên mỗi request.
- Tỷ lệ lỗi và timeout tại cùng mức tải.

ZGC thực hiện nhiều công việc đồng thời nên chi phí của collector vẫn có thể xuất hiện dưới dạng CPU consumption. Khi tăng số GC threads hoặc workload tạo object quá nhiều, GC có thể cạnh tranh CPU với ứng dụng. Do đó, throughput có thể giảm dù stop-the-world pauses vẫn ngắn.

### Cách benchmark công bằng

1. Dùng cùng build ứng dụng, JDK, dữ liệu và cấu hình request.
2. Giữ nguyên CPU/memory limit, số instance và network conditions.
3. Dùng cùng heap budget hoặc ghi rõ từng cấu hình heap khi so sánh.
4. Có warm-up trước measurement để tránh trộn startup/JIT với steady state.
5. Chạy nhiều lần trong khoảng đủ dài để bao phủ các chu kỳ young và old.
6. Ghi đồng thời request throughput, latency distribution, CPU, GC pause, allocation rate và memory footprint.
7. Thử cả tải ổn định lẫn burst để quan sát khả năng hấp thụ allocation spike.

Không kết luận ZGC nhanh hơn chỉ từ một lần chạy hoặc chỉ từ thời lượng GC pause. Một cấu hình có thể giảm pause nhưng tiêu thụ CPU nhiều hơn và giảm throughput; lựa chọn phải phù hợp SLA thực tế.

## 6. Đánh giá bộ nhớ và heap headroom

ZGC là collector đồng thời, vì vậy heap phải đủ lớn để vừa chứa **live set** vừa có khoảng trống cho ứng dụng tiếp tục cấp phát trong khi GC đang chạy.

Các đại lượng cần phân biệt:

| Đại lượng | Ý nghĩa |
|---|---|
| Allocated bytes/rate | Tốc độ ứng dụng tạo object mới |
| Live set | Lượng object còn được tham chiếu sau khi thu gom |
| Heap used | Bộ nhớ heap đang được sử dụng |
| Heap committed | Bộ nhớ heap JVM đã commit để sử dụng |
| -Xmx | Giới hạn heap tối đa |
| Headroom | Khoảng trống còn lại cho allocation trong lúc GC xử lý |
| RSS / process memory | Bộ nhớ vật lý tiến trình đang chiếm, gồm heap và nhiều vùng native khác |

### Live set và allocation rate

Hai ứng dụng có cùng heap size có thể cần headroom khác nhau nếu allocation rate khác nhau. Ứng dụng tạo nhiều object tạm thời trong mỗi request có thể tiêu thụ bộ nhớ nhanh hơn ứng dụng giữ ít object nhưng sống lâu.

Nếu heap thường xuyên tiến gần -Xmx, hãy kiểm tra:

- Allocation rate có tăng đột biến không?
- Live set sau các chu kỳ có tăng dần không?
- Object sống lâu có được giữ bởi cache, collection hoặc static reference không?
- Có nhiều request đồng thời làm tăng số object đang sống không?
- CPU dành cho concurrent GC có đủ để thu hồi bộ nhớ trước khi ứng dụng cần thêm không?

Nếu mức sử dụng sau GC vẫn tăng qua các khoảng đo tương đương, cần điều tra object retention hoặc memory leak. Nếu live set ổn định nhưng heap vẫn thiếu headroom trong lúc burst, có thể vấn đề nằm ở tốc độ cấp phát hoặc giới hạn heap.

### RSS không phải heap used

RSS của tiến trình còn bao gồm metaspace, code cache, thread stacks, direct buffers, native libraries, GC metadata và các vùng native khác. Do đó, RSS cao không tự chứng minh heap bị rò rỉ.

Khi cần tách vùng native, bật Native Memory Tracking từ lúc JVM khởi động:

~~~shell
java -XX:NativeMemoryTracking=summary -XX:+UseZGC -Xmx8g -jar application.jar
~~~

Sau đó lấy summary:

~~~shell
jcmd <pid> VM.native_memory summary
~~~

NMT có overhead và chỉ theo dõi các nhóm bộ nhớ native mà JVM quản lý. Kết hợp kết quả với container/OS metrics và GC log để hiểu tổng footprint.

## 7. Tìm dấu hiệu thiếu headroom và allocation stall

Một lợi thế của ZGC là xử lý phần lớn công việc đồng thời. Tuy nhiên, nếu ứng dụng cấp phát nhanh hơn khả năng GC thu hồi và heap không còn đủ khoảng trống, application thread có thể phải chờ bộ nhớ. Sự kiện allocation stall là dấu hiệu cần điều tra ngay cả khi pause time vẫn thấp.

Các nguyên nhân thường gặp:

- -Xmx quá thấp so với live set cộng headroom cần thiết.
- Allocation burst cao hơn dự kiến.
- Concurrent GC bị thiếu CPU vì container bị giới hạn hoặc có workload khác cạnh tranh.
- Nhiều object sống lâu làm live set tăng.
- Tải request đồng thời tăng, khiến tổng số object đang sống tăng theo.
- Ứng dụng giữ object trong cache hoặc queue lâu hơn dự kiến.

Thứ tự xử lý nên là:

1. Xác nhận live set và allocation rate.
2. Kiểm tra heap headroom tại thời điểm stall.
3. Kiểm tra CPU availability và concurrent GC activity.
4. Giảm allocation không cần thiết hoặc giới hạn concurrency ở tầng ứng dụng nếu phù hợp.
5. Đánh giá lại -Xmx và soft limit.
6. Chỉ thay đổi số GC threads sau khi có dữ liệu cho thấy GC thiếu CPU hoặc đang cạnh tranh CPU quá mức.

Không nên coi việc tăng heap là cách chữa mọi vấn đề. Nếu live set tăng không ngừng do reference bị giữ lại, heap lớn hơn chỉ kéo dài thời gian trước khi gặp lại vấn đề.

## 8. Cấu hình heap và tác động tới footprint

### -Xmx: giới hạn heap tối đa

-Xmx là tham số tuning chính của ZGC. Hãy chọn giá trị đủ chứa live set và headroom trong workload xấu nhất có thể dự đoán. Đừng đặt -Xmx bằng toàn bộ memory limit của container vì JVM còn cần native memory, thread stacks, metaspace và các vùng khác.

### -XX:SoftMaxHeapSize: giới hạn mềm

SoftMaxHeapSize cho ZGC một mục tiêu mềm để điều chỉnh heap. ZGC cố gắng giữ heap không vượt giới hạn này, nhưng vẫn có thể dùng thêm bộ nhớ cho tới -Xmx nếu cần tránh ứng dụng phải chờ GC.

Ví dụ:

~~~shell
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar application.jar
~~~

Ở đây 6 GB là soft limit cho heuristic; 8 GB vẫn là hard maximum. Giá trị cụ thể phải dựa trên live set, allocation rate và memory budget của tiến trình.

### Trả bộ nhớ chưa dùng về hệ điều hành

ZGC mặc định có thể uncommit vùng heap không còn cần thiết. -XX:ZUncommitDelay xác định thời gian vùng nhớ phải không được dùng trước khi đủ điều kiện uncommit; mặc định là 300 giây.

Việc commit/uncommit trong lúc ứng dụng chạy có thể ảnh hưởng latency. Với workload cực kỳ nhạy latency và có memory budget đủ lớn, có thể thử cố định heap:

~~~shell
java -XX:+UseZGC -Xms8g -Xmx8g -XX:+AlwaysPreTouch -jar application.jar
~~~

Khi -Xms bằng -Xmx, heap không thể co xuống dưới mức tối thiểu đó nên uncommit bị vô hiệu hóa ngầm. AlwaysPreTouch yêu cầu JVM chạm các trang heap trước khi cấp cho ứng dụng, giúp tránh một phần chi phí page-in trong lúc chạy nhưng làm tăng thời gian khởi động và footprint ban đầu.

Không áp dụng cấu hình cố định heap mặc định cho mọi dịch vụ. Với môi trường nhiều container hoặc memory limit chặt, khả năng trả memory cho hệ điều hành có thể quan trọng hơn việc giảm một phần latency do commit/uncommit.

## 9. Dùng JFR và JDK Mission Control để bổ sung GC log

GC log cho biết chu kỳ và phase timing. **Java Flight Recorder (JFR)** cung cấp thêm timeline sự kiện JVM và ứng dụng; **JDK Mission Control (JMC)** giúp phân tích recording.

Có thể bắt đầu một recording khi JVM đang chạy:

~~~shell
jcmd <pid> JFR.start name=ZGCProfile settings=profile duration=120s filename=zgclatency.jfr
~~~

Profile thu thập nhiều dữ liệu hơn template default, do đó có thể có overhead lớn hơn. Chọn khoảng ghi đủ đại diện cho workload và không bật profiling nặng kéo dài nếu chưa cần thiết.

Trong JMC, tập trung vào:

- **Garbage Collections / GC Phases:** đối chiếu chu kỳ, pause và pha concurrent.
- **Memory / Allocation:** tìm class và stack trace tạo nhiều object.
- **Threads:** phát hiện thread bị block, chờ hoặc tranh chấp.
- **CPU / Method Profiling:** tìm phần code chiếm CPU, phân biệt chi phí ứng dụng với chi phí GC.
- **I/O và Locks:** phát hiện request chậm do network, file hoặc lock thay vì GC.

JFR giúp kết nối sự kiện GC với hành vi ứng dụng theo timestamp. Ví dụ, nếu p99 tăng cùng thời điểm concurrent GC tiêu thụ CPU cao, hãy kiểm tra CPU saturation; nếu p99 tăng mà GC pause không tăng, hãy kiểm tra thread, lock, I/O và queueing.

## 10. Đọc dấu hiệu và chọn hướng điều tra

| Dấu hiệu | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| Pause ngắn nhưng request p99 cao | CPU contention, I/O, lock, allocation stall | Ghép GC log với JFR, APM và thread metrics |
| GC cycle xuất hiện dày | Allocation rate cao hoặc heap headroom thấp | Xem allocation profile, live set và -Xmx |
| Concurrent GC chiếm CPU đáng kể | GC tranh CPU với application threads | Kiểm tra CPU quota, số core và workload |
| Heap sau GC tăng qua thời gian | Object retention hoặc live set tăng | JFR allocation, heap dump và phân tích reference |
| RSS cao nhưng heap used thấp | Native memory, committed heap hoặc thread stacks | OS metrics và NMT |
| Có allocation stall | GC không thu hồi kịp nhu cầu cấp phát | Kiểm tra headroom, burst, live set và CPU |
| Memory footprint giảm chậm sau khi tải kết thúc | Uncommit delay hoặc object còn sống | Kiểm tra ZUncommitDelay, live set và thời gian quan sát |
| Pause bất thường tại safepoint | Có thể là công việc JVM khác hoặc hệ điều hành | Đối chiếu safepoint log, JFR và OS scheduling |

Không suy ra memory leak chỉ từ một lần heap tăng. Cần so sánh nhiều chu kỳ tương đương, sau khi workload và cache đã ổn định. Heap dump có thể giúp tìm retained objects và đường tham chiếu tới GC roots, nhưng nên dùng khi đã có giả thuyết rõ vì việc tạo dump có thể ảnh hưởng mạnh tới ứng dụng.

## 11. Quy trình đánh giá Generational ZGC trên ứng dụng

Một quy trình có thể lặp lại:

1. **Định nghĩa SLA:** chốt p99/p99.9, throughput tối thiểu, error rate và memory budget.
2. **Ghi baseline:** đo với workload thật hoặc workload tổng hợp có phân bố tương đương.
3. **Bật GC log:** ghi gc* và safepoint* với timestamp, GC ID và rotation.
4. **Ghi JFR:** lấy recording trong khoảng có tải bình thường và trong khoảng xảy ra vấn đề.
5. **Phân tích latency:** so pause distribution với request latency distribution và timeout.
6. **Phân tích throughput:** đo request/second, CPU/request và mức tải hoàn tất.
7. **Phân tích memory:** đo allocation rate, live set, heap committed/used, headroom và RSS.
8. **Tìm nguyên nhân:** xác định vấn đề thuộc pause, concurrent CPU, allocation, retention hay native memory.
9. **Thay đổi từng yếu tố:** ví dụ chỉ thay -Xmx hoặc soft limit trong một lần thử; không đổi đồng thời nhiều cờ.
10. **Đo lại:** dùng cùng dataset, tải, thời lượng và cấu hình máy để so sánh.

Bảng kết quả nên lưu các thông tin:

| Nhóm | Số liệu cần ghi |
|---|---|
| Runtime | JDK build, GC, JVM flags, container CPU/memory |
| Workload | Request/s, phân bố request, payload, burst pattern |
| Latency | p50, p95, p99, p99.9, max, timeout |
| Throughput | Request/s hoặc transaction/s, error rate |
| GC | Chu kỳ Young/Old, cause, pause p50/p99/max, tổng pause, concurrent phase |
| Allocation | Allocation rate, allocation stall nếu có |
| Heap | Used, committed, live set sau chu kỳ, -Xmx, headroom |
| Process | RSS, native memory, CPU usage |
| Kết luận | SLA đạt/không đạt và thay đổi nào tạo khác biệt |

Không dùng số liệu giả định làm bằng chứng hiệu năng. Một kết luận chỉ đáng tin khi nhiều lần chạy cho kết quả nhất quán và môi trường đo được ghi lại đầy đủ.

## 12. Checklist khi review GC log

- [ ] Xác nhận JVM đang chạy Generational ZGC trên JDK hiện hành.
- [ ] Không dùng cờ ZGenerational hoặc non-generational mode đã bị loại bỏ.
- [ ] Bật Unified Logging bằng -Xlog:gc* và lưu safepoint khi cần.
- [ ] Có timestamp, uptime, level, tags và GC ID.
- [ ] Nhóm các dòng cùng GC ID trước khi diễn giải chu kỳ.
- [ ] Phân biệt pause phases với concurrent phases.
- [ ] Đo request p99/p99.9 cùng thời điểm với GC events.
- [ ] Đo throughput ở cấp ứng dụng, không suy ra từ GC log.
- [ ] Theo dõi allocation rate, live set và heap headroom.
- [ ] Phân biệt heap used/committed với RSS và native memory.
- [ ] Điều tra allocation stall, CPU contention và object retention.
- [ ] Chỉ thay đổi heap/GC flags sau khi có dữ liệu và đo lại bằng cùng workload.

## Tài liệu tham khảo

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Garbage Collector Implementation — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-collector-implementation.html)
- [The java Command — Java SE 27, Unified Logging and ZGC options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Flight Recorder — JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)

