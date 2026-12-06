# Phân biệt dừng do GC với các khoảng dừng runtime khác

## Mục tiêu bài học

Khi một ứng dụng Java bị đứng trong vài chục hoặc vài trăm mili giây, nguyên nhân không nhất thiết là garbage collection (GC). JVM có những khoảng dừng toàn cục để thực hiện công việc runtime tại safepoint; GC có thể dùng các khoảng dừng đó, nhưng nhiều thao tác khác cũng cần safepoint. Ngoài ra, tiến trình có thể chậm do hệ điều hành không cấp CPU, container bị throttling, page fault, I/O hoặc contention mà không hề có một lần dừng toàn JVM.

Muốn điều tra latency đúng, cần phân biệt ba khoảng thời gian: thời gian các thread đi đến safepoint, thời gian JVM thực hiện VM operation khi ứng dụng đã dừng, và những khoảng trễ bên ngoài cơ chế safepoint. Nếu chỉ nhìn một dòng GC log hoặc một đỉnh latency, rất dễ quy kết nhầm nguyên nhân.

Bài học này giải thích safepoint, stop-the-world GC, các VM operation không thuộc GC, thread-local handshake và cách kết hợp GC log, safepoint log, JFR, thread dump cùng metric ứng dụng.

Sau bài học, bạn có thể:

- Giải thích safepoint và vì sao JVM cần đưa thread đến trạng thái an toàn.
- Phân biệt thời gian đồng bộ đến safepoint với thời gian thực hiện công việc tại safepoint.
- Nhận diện GC pause và các safepoint không do GC.
- Phân biệt safepoint toàn cục với thread-local handshake.
- Nhận diện độ trễ do OS, container, I/O và contention.
- Bật và đọc unified logging trên JDK 9+ cùng các cờ chẩn đoán trên JDK 8.
- Dùng JFR và timestamp để tương quan GC, safepoint và latency ứng dụng.
- Xây dựng quy trình xác định nguyên nhân pause thay vì dựa vào một chỉ số đơn lẻ.

## 1. Safepoint là gì?

Safepoint là trạng thái mà JVM có thể tạm dừng hoặc điều phối các Java thread để thực hiện một số thao tác runtime một cách an toàn. Tại điểm này, JVM có thể xác định trạng thái thực thi của thread, vị trí các object reference và thông tin cần thiết để thực hiện GC, deoptimization hoặc các VM operation khác.

Safepoint không phải là một thread đặc biệt và cũng không phải là một vùng nhớ. Đây là cơ chế phối hợp giữa JVM và các thread đang chạy.

Trong HotSpot, nhiều đoạn mã được biên dịch có safepoint poll. Interpreter và runtime cũng có các cơ chế kiểm tra trạng thái. Khi VM yêu cầu safepoint, Java thread đang chạy sẽ đi qua điểm kiểm tra thích hợp và tham gia handshake toàn cục. Khi các thread cần thiết đã ở trạng thái an toàn, VM thread có thể thực hiện VM operation.

Có thể hình dung chu trình như sau:

~~~mermaid
sequenceDiagram
    participant VM as JVM VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C
    VM->>A: Yêu cầu safepoint
    VM->>B: Yêu cầu safepoint
    VM->>C: Yêu cầu safepoint
    A->>VM: Đến safepoint poll
    C->>VM: Đến safepoint poll
    B->>VM: Đến trạng thái an toàn
    Note over VM,C: Các thread cần thiết đã dừng
    VM->>VM: Thực hiện VM operation
    VM-->>A: Cho phép tiếp tục
    VM-->>B: Cho phép tiếp tục
    VM-->>C: Cho phép tiếp tục
~~~

Sơ đồ mô tả ý tưởng tổng quát. Các thread đang ở trạng thái blocked hoặc native có thể được xem là an toàn theo quy tắc của runtime mà không cần thực hiện cùng một poll như thread đang chạy Java code. Một số vùng native đặc biệt, chẳng hạn JNI critical section, có thể làm phức tạp hoặc trì hoãn việc đạt trạng thái an toàn.

### 1.1. Vì sao JVM cần safepoint?

Một số thao tác cần trạng thái thread nhất quán trên toàn JVM hoặc trên một tập thread rộng. Ví dụ:

- Di chuyển hoặc cập nhật object trong GC cần biết reference đang nằm ở đâu.
- Deoptimization cần tái dựng trạng thái Java từ mã máy đã tối ưu.
- Một số thao tác liên quan đến class metadata, class redefinition hoặc heap inspection cần phối hợp với thread đang thực thi.
- JVM cần thực hiện một số VM operation chỉ khi các thread Java không ở giữa một trạng thái mà operation không thể quan sát an toàn.

Không phải mọi hoạt động GC đều cần dừng toàn bộ ứng dụng trong suốt chu kỳ. Nhiều collector có các pha concurrent chạy song song với application thread. Safepoint thường gắn với các pha cần dừng ứng dụng, không đồng nghĩa mọi công việc GC đều là stop-the-world.

### 1.2. Safepoint không phải mọi lần thread bị block

Một thread chờ monitor, chờ socket hoặc ngủ bằng Thread.sleep không đồng nghĩa toàn JVM đã vào safepoint. Đây là trạng thái của một thread hoặc một nhóm thread. Safepoint là sự phối hợp ở cấp JVM để các thao tác runtime có thể thực hiện an toàn.

Ngược lại, khi JVM yêu cầu safepoint, một thread có thể mất thời gian mới đến được điểm poll phù hợp. Khoảng thời gian đó góp phần tạo ra độ trễ trước khi VM operation thực sự bắt đầu.

## 2. Ba thành phần thời gian cần tách biệt

Khi đọc safepoint log, cần phân biệt ít nhất ba phần:

1. **Thời gian đạt safepoint (time to safepoint / synchronization time):** từ khi JVM yêu cầu dừng đến khi các thread cần thiết đã đến trạng thái an toàn.
2. **Thời gian thực hiện VM operation:** thời gian JVM thực hiện công việc tại safepoint, ví dụ một pha GC stop-the-world hoặc thao tác runtime khác.
3. **Thời gian cleanup và resume:** một số công việc chuẩn bị/kết thúc ở safepoint và việc cho các thread tiếp tục chạy.

Tên trường và cách tính tổng thời gian thay đổi theo phiên bản JVM và định dạng log. Điều quan trọng là không gộp thời gian các thread đi đến safepoint với thời gian VM operation thành một con số rồi mặc định toàn bộ là thời gian GC.

### 2.1. Synchronization time có thể dài dù VM operation ngắn

Ví dụ một VM operation chỉ cần 3 ms, nhưng JVM mất 45 ms để tất cả thread đến safepoint. Người dùng có thể quan sát một khoảng dừng gần 48 ms, trong đó phần lớn không phải GC work.

Các nguyên nhân có thể khiến một thread đến safepoint chậm:

- Thread đang chạy một đoạn mã dài trước safepoint poll tiếp theo.
- Một vòng lặp hoặc đoạn mã native không hợp tác theo cách runtime mong đợi.
- Thread đang ở vùng JNI critical hoặc native transition có ràng buộc đặc biệt.
- Thread bị OS deschedule hoặc container CPU throttling trong lúc JVM chờ.
- CPU bận khiến thread cần thêm thời gian để thực hiện safepoint poll.

Trong HotSpot, compiler thường chèn safepoint poll ở những vị trí phù hợp như loop backedge và method transition. Không nên suy luận rằng mọi lệnh bytecode đều có poll hoặc mọi thread native đều luôn cản safepoint; hành vi cụ thể phụ thuộc trạng thái thread và implementation.

### 2.2. VM operation có thể dài dù synchronization rất nhanh

Nếu mọi thread đến safepoint nhanh nhưng VM operation thực hiện heap operation hoặc deoptimization tốn nhiều thời gian, phần dừng chính nằm ở công việc của JVM.

Ví dụ:

- Full GC hoặc một pha GC stop-the-world.
- Heap inspection hoặc heap dump trong một số đường thực hiện.
- Class redefinition hoặc thao tác runtime cần đồng bộ toàn cục.
- Deoptimization quy mô lớn do một dependency hoặc giả định tối ưu bị invalidated.
- Các VM operation khác tùy HotSpot và phiên bản.

Tên VM operation trong log có thể giúp phân loại, nhưng cần đối chiếu với GC log, JFR và bối cảnh runtime.

### 2.3. Ví dụ đọc thời gian

Giả sử log cho thấy:

~~~text
Reaching safepoint: 42.0 ms
At safepoint: 5.0 ms
Total stopped interval: about 47.0 ms
~~~

Diễn giải:

- Phần lớn thời gian dừng đến từ việc chờ thread đạt trạng thái an toàn.
- VM operation tại safepoint chỉ chiếm khoảng 5 ms.
- Nếu đây là GC pause, chỉ tối ưu collector có thể không giải quyết được phần 42 ms; cần tìm thread hoặc điều kiện làm chậm synchronization.

Các nhãn trên là minh họa khái niệm, không phải định dạng log cố định của mọi JDK.

## 3. GC pause và stop-the-world

Stop-the-world (STW) là khoảng thời gian application thread bị dừng để JVM thực hiện một công việc cần trạng thái nhất quán. Nhiều GC operation có pha STW, nhưng GC cycle có thể bao gồm cả pha concurrent.

Ví dụ một chu kỳ GC có thể gồm:

~~~mermaid
flowchart TD
    A["Application chạy"] --> B["STW pause: khởi tạo hoặc đánh dấu"]
    B --> C["Concurrent GC work + application chạy"]
    C --> D["STW pause: hoàn tất đánh dấu / xử lý tham chiếu"]
    D --> E["Concurrent GC work"]
    E --> F["STW pause: evacuation / reclaim tùy collector"]
    F --> G["Application tiếp tục"]
~~~

Đây là sơ đồ tổng quát. Số pha, tên pha và cách tổ chức khác nhau giữa Serial, Parallel, G1, ZGC, Shenandoah và các phiên bản JDK.

### 3.1. GC log thể hiện pause như thế nào?

Trên HotSpot JDK 9+, GC log thường có các dòng dạng:

~~~text
[12.345s][info][gc] GC(17) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 8.7ms
~~~

Dòng minh họa có:

- Thời điểm tương đối từ lúc JVM khởi động.
- ID của GC event.
- Loại pause và lý do.
- Heap occupancy trước/sau và dung lượng heap.
- Thời lượng pause.

Định dạng thật phụ thuộc collector, JDK và log tags được bật. Dòng pause cho biết GC event có một khoảng dừng ứng dụng; nó không tự giải thích synchronization time hoặc mọi độ trễ bên ngoài JVM.

### 3.2. Concurrent GC không đồng nghĩa không có pause

ZGC và Shenandoah được thiết kế để phần lớn công việc thu gom diễn ra concurrent, nhưng vẫn có những pha ngắn cần phối hợp thread hoặc thực hiện thao tác STW. G1 cũng có các pha concurrent và các pause STW. Không nên mô tả collector concurrent là “không bao giờ dừng ứng dụng”.

### 3.3. GC pause và safepoint

GC pause thường được thực hiện trong một VM operation cần safepoint. Tuy nhiên:

- Không phải mọi safepoint đều là GC.
- Không phải toàn bộ thời gian một GC cycle đều là safepoint.
- Thời gian đạt safepoint có thể lớn hơn thời gian GC operation.
- GC concurrent có thể gây CPU contention và latency tăng dù không dừng toàn bộ application thread.

Do đó, hãy ghép GC log với safepoint log theo thời điểm và VM operation name.

## 4. Các safepoint không do GC

JVM có nhiều VM operation không liên quan trực tiếp đến thu gom rác nhưng vẫn có thể cần safepoint toàn cục.

Ví dụ tùy HotSpot/JDK:

- **Deoptimization:** chuyển mã đã tối ưu về trạng thái thực thi khác khi giả định tối ưu không còn hợp lệ.
- **Class redefinition/retransformation:** thay đổi định nghĩa lớp qua instrumentation.
- **Một số thao tác heap inspection/dump:** cần phối hợp thread để quan sát heap nhất quán.
- **Một số thao tác class unloading hoặc metadata:** tùy cơ chế runtime và collector.
- **Một số thao tác đồng bộ runtime hoặc compiler:** tùy phiên bản và trạng thái JVM.
- **Biased locking revocation:** có thể thấy trong các JDK cũ; cơ chế biased locking đã thay đổi và bị loại bỏ ở các JDK mới, nên không xem đây là nguyên nhân phổ quát hiện nay.

Tên cụ thể của VM operation có thể xuất hiện trong safepoint log. Không suy luận từ một tên nội bộ nếu chưa đối chiếu phiên bản HotSpot đang chạy.

### 4.1. Deoptimization pause

JIT có thể tối ưu dựa trên profile và dependency. Khi giả định không còn đúng, JVM có thể invalidated nmethod và deoptimize frame đang chạy. Một số đợt deoptimization cần phối hợp nhiều thread và có thể liên quan đến safepoint.

Nếu ứng dụng có nhiều class loading, instrumentation, dynamic class generation hoặc profile thay đổi liên tục, hãy xem compilation/deoptimization events và class loading logs cùng với safepoint log.

### 4.2. Class redefinition và instrumentation

Agent dùng Instrumentation API có thể yêu cầu redefine hoặc retransform class. JVM cần cập nhật metadata và đảm bảo thread đang chạy không quan sát trạng thái lớp không nhất quán. Tùy thao tác và implementation, việc này có thể gây VM operation hoặc safepoint.

Nếu pause xuất hiện cùng thời điểm với agent attach, hot reload hoặc công cụ instrumentation, kiểm tra log của agent và VM operation thay vì chỉ xem GC.

### 4.3. Heap dump và diagnostic operation

Một số thao tác chẩn đoán cần phối hợp runtime và có thể gây pause đáng kể. Ví dụ tạo heap dump có thể làm tiến trình dừng hoặc tăng tải I/O tùy cách thực hiện, kích thước heap và implementation.

Không mặc định mọi lệnh jcmd đều gây một global safepoint giống nhau. Hãy quan sát safepoint log và tài liệu của lệnh cụ thể. Khi thu heap dump trong production, đánh giá tác động latency, disk I/O và dung lượng file trước.

## 5. Thread-local handshake khác safepoint toàn cục

JDK 10 giới thiệu cơ chế thread-local handshakes trong HotSpot qua JEP 312. Handshake cho phép JVM yêu cầu một thao tác trên một thread cụ thể mà không nhất thiết phải đưa tất cả Java thread vào một safepoint toàn cục.

Một thread được yêu cầu sẽ thực hiện callback/operation ở một trạng thái an toàn của chính nó khi đến điểm kiểm tra phù hợp. Các thread không liên quan có thể tiếp tục chạy.

### 5.1. So sánh

| Đặc điểm | Global safepoint | Thread-local handshake |
|---|---|---|
| Phạm vi | Phối hợp toàn cục với các Java thread liên quan | Một thread hoặc một tập thread được chọn |
| Ảnh hưởng ứng dụng | Có thể dừng application thread trên diện rộng | Hạn chế ảnh hưởng đến thread mục tiêu |
| Mục đích | VM operation cần trạng thái toàn cục nhất quán | Thao tác chỉ cần trạng thái của thread cụ thể |
| Đồng bộ | Chờ các thread cần thiết đạt trạng thái an toàn | Chờ thread mục tiêu xử lý handshake |
| Ví dụ khái niệm | Một số pha GC STW hoặc VM operation toàn cục | Một số thao tác runtime/thread-local trên HotSpot |

Handshake không phải cách thay thế mọi safepoint. Nếu thao tác cần toàn bộ heap hoặc toàn bộ thread ở trạng thái nhất quán, global safepoint vẫn có thể cần thiết.

### 5.2. Vì sao handshake có ích?

Trước khi có cơ chế này, một số thao tác vốn chỉ cần phối hợp với một thread có thể phải dùng cơ chế dừng rộng hơn. Thread-local handshake giúp giảm số thread bị ảnh hưởng và tránh global pause không cần thiết cho loại thao tác phù hợp.

Tuy nhiên, không nên kết luận mọi JFR sampling, stack inspection hoặc thread operation đều luôn dùng handshake. Đường triển khai phụ thuộc JDK, công cụ và loại operation.

## 6. Các khoảng dừng runtime không phải safepoint

Ứng dụng có thể ngừng tiến triển trong khi JVM không yêu cầu global safepoint. Một số nguyên nhân thường gặp:

### 6.1. OS scheduling và CPU throttling

Nếu container vượt quota CPU, cgroup có thể throttle tiến trình. Java thread không được cấp CPU trong khoảng thời gian đó. Đây là pause từ góc nhìn request, nhưng không phải GC pause và cũng không nhất thiết là safepoint.

Dấu hiệu:

- CPU throttling metric tăng.
- CPU usage bị giới hạn gần quota.
- Application latency tăng nhưng GC/safepoint logs không có pause tương ứng.
- Nhiều thread không được chạy dù đang runnable.

Cần kiểm tra cgroup CPU quota/throttling, host load, run queue và CPU utilization.

### 6.2. Page fault, swapping và memory pressure

Page fault có thể làm thread phải chờ kernel nạp trang bộ nhớ. Nếu hệ thống swapping mạnh hoặc memory pressure cao, latency có thể tăng đột biến dù JVM không thực hiện GC pause.

Kiểm tra major page fault, swap-in/out, memory pressure, RSS và hoạt động của kernel/host.

### 6.3. Blocking I/O và network

Một thread chờ socket, file, DNS hoặc database có thể không tiến triển. Chỉ thread đó hoặc nhóm thread liên quan bị chờ; các thread khác vẫn có thể chạy.

Nếu worker pool bị chiếm hết bởi các thao tác I/O chậm, toàn ứng dụng có thể trông như bị dừng. Đây là thread pool exhaustion hoặc resource wait, không phải global safepoint.

### 6.4. Lock contention và monitor wait

Một thread bị block chờ monitor hoặc synchronizer có thể làm request chậm. Nếu nhiều request cần cùng lock, tail latency tăng. Tuy nhiên, đây là contention cục bộ, không phải STW pause toàn JVM.

Dùng thread dump và JFR monitor/park events để xác định lock owner, waiter và thời gian chờ.

### 6.5. Concurrent GC và compiler contention

GC concurrent, JIT compiler và application thread có thể cùng cạnh tranh CPU, memory bandwidth hoặc cache. Ứng dụng chậm đi dù không có global pause tương ứng.

Ví dụ, concurrent marking chạy cùng application có thể tiêu thụ CPU đáng kể. Khi CPU quota thấp, phần CPU còn lại cho ứng dụng giảm. Đây là chi phí concurrent work, không phải thời gian STW.

## 7. Đọc safepoint log trên JDK 9 trở lên

JDK 9 giới thiệu unified logging. HotSpot có tag safepoint để ghi thông tin về việc đạt safepoint và VM operation.

Ví dụ bật log:

~~~bash
java -Xlog:safepoint*=debug,gc*=info -jar app.jar
~~~

Có thể ghi ra file với timestamp và uptime:

~~~bash
java -Xlog:safepoint*=debug,gc*=info:file=runtime-pause.log:time,uptime,level,tags -jar app.jar
~~~

Cú pháp tag và mức log được hỗ trợ tùy phiên bản. Dùng:

~~~bash
java -Xlog:help
~~~

để xem tag, level, decorator và output options của JVM đang chạy.

### 7.1. Các thông tin cần tìm

Tùy phiên bản HotSpot và mức log, safepoint output có thể cho biết:

- VM operation hoặc lý do yêu cầu safepoint.
- Thời điểm bắt đầu/kết thúc.
- Thời gian đồng bộ thread.
- Thời gian VM operation.
- Thời gian cleanup.
- Tổng thời gian application thread bị dừng.
- Thông tin thread hoặc trạng thái liên quan nếu bật mức log chi tiết.

Không phải mọi build đều in đầy đủ mọi trường ở mức info. Khi cần chẩn đoán, bật debug có kiểm soát và xem output thật.

### 7.2. Ví dụ phân tích một dòng

Một log minh họa có thể thể hiện:

~~~text
Safepoint "G1CollectForAllocation", Reaching safepoint: 4.2 ms, At safepoint: 7.8 ms
~~~

Cách đọc:

- Tên operation gợi ý đây là thao tác GC do nhu cầu cấp phát.
- JVM mất 4.2 ms để các thread cần thiết đến trạng thái an toàn.
- VM operation và công việc ở safepoint chiếm khoảng 7.8 ms theo cách tính của log.
- Cần ghép với GC log để biết pha GC, dung lượng heap và nguyên nhân kích hoạt.

Dòng trên là ví dụ minh họa, không phải output chuẩn cố định. Tên VM operation và cách log trình bày thay đổi theo collector/JDK.

### 7.3. Tương quan GC và safepoint log

Giả sử cùng timestamp có:

~~~text
GC(42) Pause Young ... 9.1ms
Safepoint "G1CollectForAllocation" ... Reaching safepoint: 1.0ms, At safepoint: 9.0ms
~~~

Có thể suy luận hai log đang mô tả cùng một hoạt động GC pause hoặc các phần liên quan của nó. Hãy xác nhận bằng timestamp, GC ID, VM operation và thời lượng; không cộng hai duration một cách máy móc vì các log có thể mô tả khoảng thời gian chồng lấp.

Nếu safepoint log có VM operation không liên quan GC và không có GC pause tương ứng, điều đó gợi ý pause runtime không do GC.

## 8. Chẩn đoán trên JDK 8

JDK 8 chưa có unified logging. HotSpot cung cấp các cờ legacy có thể hỗ trợ điều tra:

~~~bash
java ^
  -XX:+PrintGCDetails ^
  -XX:+PrintGCDateStamps ^
  -Xloggc:gc.log ^
  -XX:+PrintGCApplicationStoppedTime ^
  -XX:+PrintSafepointStatistics ^
  -XX:PrintSafepointStatisticsCount=1 ^
  -jar app.jar
~~~

Ý nghĩa khái quát:

- PrintGCDetails: ghi chi tiết GC.
- PrintGCDateStamps: thêm timestamp dạng ngày giờ vào GC log.
- Xloggc: chỉ định file log GC.
- PrintGCApplicationStoppedTime: ghi thời gian application threads bị dừng.
- PrintSafepointStatistics: ghi thống kê safepoint.
- PrintSafepointStatisticsCount: điều khiển số lần thống kê được in theo hành vi của bản HotSpot.

Các cờ có thể khác theo vendor/build và một số bản JDK 8 đã được cập nhật backport. Kiểm tra cờ bằng java -XX:+PrintFlagsFinal -version và tài liệu của bản runtime cụ thể.

### 8.1. Đọc thống kê safepoint

Một số output legacy có các nhóm thông tin như:

- VM operation name.
- Số thread đang chạy và số thread cần đồng bộ.
- Thời gian spin, block, sync.
- Thời gian cleanup và VM operation.

Tên cột thay đổi giữa các bản HotSpot. Hãy dùng header của log làm chuẩn, không sao chép cách diễn giải từ một phiên bản khác.

### 8.2. So sánh JDK 8 và JDK 9+

| Nhu cầu | JDK 8 HotSpot | JDK 9+ HotSpot |
|---|---|---|
| GC log | PrintGCDetails, Xloggc | -Xlog:gc* |
| Application stopped time | PrintGCApplicationStoppedTime | Safepoint/unified logging và GC log |
| Safepoint statistics | PrintSafepointStatistics | -Xlog:safepoint*=... |
| Kiểm tra cờ | PrintFlagsFinal | PrintFlagsFinal, VM.flags -all |
| JFR | Phụ thuộc bản phân phối JDK 8 và Flight Recorder availability | JFR tích hợp trong các JDK OpenJDK hiện đại |

## 9. Java Flight Recorder cho pause analysis

JFR ghi các sự kiện runtime theo timeline, giúp tương quan safepoint, GC, thread và latency.

Bắt recording trong thời gian ngắn:

~~~bash
jcmd <pid> JFR.start name=pause-study settings=profile duration=120s filename=pause-study.jfr
~~~

Đọc tổng quan:

~~~bash
jfr summary pause-study.jfr
jfr metadata pause-study.jfr
~~~

Tùy phiên bản JDK và recording settings, các event hữu ích có thể gồm:

- jdk.GarbageCollection: thông tin chu kỳ GC.
- jdk.GCPhasePause: pha GC có dừng ứng dụng.
- jdk.SafepointBegin: bắt đầu safepoint.
- jdk.SafepointStateSynchronization: đồng bộ thread đến safepoint.
- jdk.SafepointCleanup: cleanup tại safepoint.
- jdk.ExecuteVMOperation: thực thi VM operation.

Tên event, field và mức ghi có thể thay đổi theo phiên bản. Hãy kiểm tra jfr metadata của recording và không giả định event có mặt trong mọi JDK/profile.

Có thể in event nếu chúng được ghi:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.SafepointBegin,jdk.SafepointStateSynchronization,jdk.SafepointCleanup,jdk.ExecuteVMOperation pause-study.jfr
~~~

### 9.1. JFR giúp trả lời điều gì?

- Có GC pause nào trùng thời điểm latency spike không?
- Safepoint synchronization mất bao lâu?
- VM operation nào đang chạy tại thời điểm dừng?
- Có nhiều VM operation không liên quan GC trong khoảng thời gian lỗi không?
- Concurrent GC hoặc compiler activity có cạnh tranh CPU không?
- Thread nào có stack/call path liên quan đến hoạt động kéo dài?

JFR là dữ liệu sự kiện và sampling, không phải lúc nào cũng ghi mọi hoạt động. Nếu event bị tắt hoặc lấy mẫu, không thấy event không chứng minh hoạt động đó không xảy ra.

## 10. Dùng thread dump để tìm thread làm chậm safepoint

Khi safepoint synchronization kéo dài, cần xác định thread nào chưa đến trạng thái an toàn hoặc đang ở một trạng thái runtime đặc biệt.

Lấy thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dump có thể cho biết:

- Thread đang chạy Java code ở stack frame nào.
- Thread đang blocked, waiting hoặc timed waiting.
- Thread đang ở native method.
- Thread đang giữ monitor hoặc ownable synchronizer.
- Có worker nào đang chạy loop dài hoặc xử lý task bất thường.

Thread dump thông thường không phải lúc nào cũng chỉ ra trực tiếp “thread này làm safepoint chậm”. Hãy ghép nhiều snapshot, safepoint log và JFR. Một thread có stack native không tự động là nguyên nhân; nhiều native state được JVM xem là an toàn cho một số operation.

### 10.1. Dấu hiệu thread làm chậm synchronization

- Safepoint log cho thấy synchronization time cao lặp lại.
- Thread dump/JFR cho thấy một thread có stack hoặc trạng thái kéo dài qua nhiều lần chụp.
- Thread đó ở vùng JNI hoặc native operation có ràng buộc đặc biệt.
- Thread không được scheduling kịp do CPU pressure hoặc container throttling.
- Sau khi thread kết thúc hoặc rời vùng hoạt động, synchronization time giảm.

Không nên tự động dừng thread hoặc dùng Thread.stop() để ép safepoint. Cần sửa đường code để thread hợp tác, giới hạn native operation hoặc xử lý CPU scheduling.

## 11. Phân tích tình huống thực tế

### Tình huống A: GC pause ngắn, latency dài hơn nhiều

Metric ứng dụng cho thấy request p99 tăng 80 ms. GC log có một young pause 7 ms ở cùng khoảng thời gian. Safepoint log cho thấy synchronization mất 60 ms và VM operation khoảng 8 ms.

Diễn giải:

- Có GC pause, nhưng phần lớn thời gian dừng nằm trước khi VM operation bắt đầu.
- Tăng heap hoặc đổi collector có thể không giải quyết phần synchronization 60 ms.
- Cần xác định thread nào đến safepoint chậm và kiểm tra CPU/OS/JNI state.

### Tình huống B: Safepoint dài nhưng không có GC event

GC log không ghi pause tương ứng, nhưng safepoint log cho thấy VM operation tên liên quan đến deoptimization hoặc class redefinition kéo dài.

Diễn giải:

- Đây có thể là một safepoint runtime không do GC.
- Kiểm tra JIT compilation/deoptimization log, instrumentation agent, class loading và hot reload.
- Tương quan với thời điểm deploy hoặc công cụ chẩn đoán.

### Tình huống C: Không có safepoint dài nhưng ứng dụng vẫn chậm

GC log và safepoint log đều bình thường. Thread dump cho thấy nhiều worker đang chờ socket hoặc database connection.

Diễn giải:

- Đây không phải global safepoint pause.
- Cần kiểm tra I/O latency, connection pool, timeout và worker exhaustion.
- Tăng heap hoặc đổi GC không xử lý nguyên nhân chính.

### Tình huống D: GC concurrent làm CPU tăng

Không có STW pause dài nhưng p99 tăng khi concurrent marking hoặc relocation đang chạy.

Diễn giải:

- Concurrent GC đang cạnh tranh CPU/memory bandwidth với ứng dụng.
- Kiểm tra CPU quota, GC worker count, allocation rate và collector configuration.
- Đánh giá cả throughput và latency; không chỉ nhìn STW pause.

## 12. Quy trình điều tra pause có hệ thống

Khi thấy ứng dụng bị dừng hoặc latency spike:

1. **Định vị thời điểm:** lấy timestamp từ metric/APM và xác định request bị ảnh hưởng.
2. **Kiểm tra GC log:** tìm pause event trùng thời điểm, GC cause, collector phase và duration.
3. **Kiểm tra safepoint log:** tìm VM operation, synchronization time, time at safepoint và cleanup.
4. **Tách các thành phần:** xác định phần dừng do chờ thread, phần do VM operation và phần ngoài JVM.
5. **Đối chiếu JFR:** kiểm tra GC, safepoint, VM operation, thread, CPU và allocation events.
6. **Chụp thread dump:** nếu synchronization chậm hoặc worker bị block, chụp nhiều snapshot.
7. **Kiểm tra OS/container:** CPU throttling, run queue, page fault, swapping và host pause.
8. **Kiểm tra I/O và resource pool:** database, socket, file, queue và lock contention.
9. **Đưa ra giả thuyết có thể kiểm chứng:** mỗi giả thuyết phải khớp timestamp và duration.
10. **Thử một thay đổi có kiểm soát:** sửa đúng nguyên nhân và so sánh cùng workload.
11. **Xác nhận lại:** đo p95/p99, safepoint sync, VM operation duration, GC pause và CPU pressure.

### 12.1. Bảng phân loại nhanh

| Quan sát | Nguyên nhân ưu tiên kiểm tra |
|---|---|
| GC pause và safepoint cùng thời điểm, VM operation GC dài | GC work hoặc heap pressure |
| GC pause ngắn nhưng safepoint synchronization dài | Thread đến safepoint chậm, CPU scheduling, native/JNI state |
| Safepoint dài, VM operation không phải GC | Deoptimization, class redefinition hoặc VM operation khác |
| Không có safepoint/GC tương ứng, thread chờ socket/DB | Blocking I/O hoặc resource pool |
| Không có pause toàn cục, nhiều thread RUNNABLE và CPU throttling | OS scheduling/container quota |
| Không có pause toàn cục, nhiều thread chờ cùng monitor | Lock contention |
| GC concurrent trùng CPU pressure và latency | Cạnh tranh CPU/memory bandwidth giữa GC và ứng dụng |

Bảng này giúp ưu tiên điều tra, không thay thế việc xác nhận bằng log và timeline.

## 13. Những ngộ nhận cần tránh

- **Mọi safepoint đều do GC.** VM operation không thuộc GC cũng có thể cần safepoint.
- **GC cycle là một pause duy nhất.** Nhiều collector có cả pha concurrent và nhiều pause ngắn.
- **Thời gian đạt safepoint chính là thời gian GC.** Đây là thời gian đồng bộ thread, có thể khác đáng kể thời gian VM operation.
- **Thread bị BLOCKED nghĩa JVM đã dừng toàn cục.** Đó có thể chỉ là một thread chờ monitor.
- **Không có GC log nghĩa không có pause runtime.** Có thể có safepoint không do GC hoặc pause ngoài JVM.
- **Concurrent collector không bao giờ dừng ứng dụng.** Các collector concurrent vẫn có thể có pha STW ngắn.
- **Thread-local handshake giống global safepoint.** Handshake nhắm đến thread cụ thể; không nhất thiết dừng mọi thread.
- **Mọi thread native đều cản safepoint.** Một số native state là safepoint-safe; vùng đặc biệt mới có thể tạo ràng buộc.
- **Tăng heap sẽ sửa mọi latency spike.** Heap tuning không xử lý OS throttling, I/O, lock contention hoặc non-GC VM operation.
- **Một thread dump đủ xác định nguyên nhân.** Cần ghép nhiều snapshot và timeline của GC/safepoint/JFR.

## 14. Bài thực hành

### Bài 1: Bật GC và safepoint log

Trên JDK 17+ HotSpot, chạy ứng dụng thử nghiệm với:

~~~bash
java -Xlog:gc*=info,safepoint*=debug:file=pause.log:time,uptime,level,tags -jar app.jar
~~~

Nếu tag không được hỗ trợ ở runtime cụ thể, xem java -Xlog:help và điều chỉnh mức/tag.

Thực hiện:

1. Chạy workload có allocation đủ lớn để tạo GC.
2. Tạo một workload có class loading hoặc instrumentation nếu môi trường hỗ trợ.
3. Thu log trong một khoảng thời gian ngắn.
4. Tìm các dòng GC pause và safepoint.
5. Phân biệt synchronization time với VM operation duration.
6. Ghi lại operation name và timestamp.

### Bài 2: Tương quan JFR

1. Bắt JFR recording trong cùng workload.
2. Dùng jfr summary và jfr metadata xác nhận event có sẵn.
3. Xem GC, safepoint và VM operation events.
4. Đối chiếu timestamp với latency metric.
5. Xác định khoảng dừng nào do GC và khoảng nào do operation khác.

### Bài 3: Tách pause JVM khỏi pause bên ngoài

1. Chạy workload ổn định trong container có CPU quota giới hạn ở môi trường thử nghiệm.
2. Thu GC/safepoint log và metric throttling.
3. So sánh latency khi quota đủ và khi quota bị throttling.
4. Xác định trường hợp latency tăng nhưng không có GC/safepoint tương ứng.
5. Ghi lại bằng chứng từ OS/container metrics.

### Bài 4: Phân tích một synchronization delay

1. Tìm log có synchronization time cao.
2. Chụp nhiều thread dump quanh sự kiện nếu có thể tái hiện.
3. Kiểm tra stack, native state, CPU pressure và JNI critical section.
4. Xác định thread hoặc điều kiện làm chậm quá trình đạt safepoint.
5. Thử thay đổi workload hoặc đường native code trong môi trường test.
6. So sánh synchronization time trước và sau.

## Ghi nhớ

Safepoint là cơ chế phối hợp thread để JVM thực hiện VM operation an toàn. Khi phân tích pause, phải tách thời gian thread đạt safepoint khỏi thời gian VM operation và cleanup. GC pause thường là một safepoint operation nhưng không phải mọi safepoint đều do GC; deoptimization, class redefinition và một số thao tác runtime khác cũng có thể dừng ứng dụng. Thread-local handshake cho phép một số operation nhắm đến thread cụ thể mà không cần global safepoint. Latency spike cũng có thể đến từ OS scheduling, CPU throttling, page fault, I/O, lock contention hoặc concurrent GC cạnh tranh CPU. Hãy tương quan GC log, safepoint log, JFR, thread dump và metric hệ thống theo cùng timestamp trước khi kết luận nguyên nhân.

