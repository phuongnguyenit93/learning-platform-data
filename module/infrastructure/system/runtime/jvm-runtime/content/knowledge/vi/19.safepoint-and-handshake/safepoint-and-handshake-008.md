# Đọc log safepoint để tìm nguồn gây trễ

Một lần dừng ứng dụng trong JVM không nhất thiết bắt nguồn từ garbage collection. HotSpot còn thực hiện nhiều thao tác cần đưa các Java thread tới **safepoint**: nơi runtime có thể quan sát hoặc thay đổi trạng thái thực thi một cách an toàn. Nếu một thread mất nhiều thời gian mới tới được safepoint, thời gian chờ đồng bộ có thể kéo dài dù công việc VM thực hiện sau đó rất ngắn.

Đọc log safepoint giúp tách hai câu hỏi thường bị nhầm lẫn:

1. JVM mất bao lâu để đưa các thread ứng dụng tới trạng thái an toàn?
2. Sau khi tất cả thread đã dừng đúng điểm, thao tác VM thực sự mất bao lâu?

Câu hỏi thứ nhất liên quan tới **safepoint synchronization**; câu hỏi thứ hai liên quan tới công việc được thực hiện khi đang ở safepoint, chẳng hạn một phần của GC, deoptimization, thao tác quản lý class hoặc VM operation khác. Phân biệt hai khoảng thời gian này là bước đầu để tìm đúng nguồn gây trễ.

Bài học thuộc phạm vi runtime JVM: từ safepoint và handshake đến cách quan sát GC log, thread, JFR và hiệu năng. Các ví dụ tập trung vào HotSpot; định dạng log, tag và công cụ có thể khác giữa các nhà cung cấp hoặc phiên bản JDK.

## 1. Safepoint là gì?

Safepoint là một trạng thái thực thi mà tại đó JVM có thể dừng hoặc kiểm tra thread Java theo cách bảo đảm runtime nhìn thấy trạng thái nhất quán. Khi một thao tác toàn JVM cần safepoint, HotSpot yêu cầu các Java thread tham gia dừng tại điểm an toàn. Khi mọi thread liên quan đã tới trạng thái phù hợp, VM operation có thể chạy.

Ví dụ những công việc có thể cần safepoint hoặc một dạng đồng bộ toàn cục gồm:

- Một số pha garbage collection.
- Một số thao tác deoptimization hoặc cài đặt trạng thái runtime.
- Một số thao tác redefine/retransform class và công cụ JVMTI.
- Một số thao tác quản lý thread, heap hoặc metadata cần quan sát trạng thái nhất quán.
- Một số VM operation phục vụ chẩn đoán hoặc quản trị.

Không phải mọi GC phase, mọi thao tác JVM hay mọi API quản trị đều có cùng yêu cầu safepoint. Collector concurrent có thể thực hiện phần lớn công việc song song với ứng dụng và chỉ cần các safepoint ngắn cho một số pha cụ thể.

### 1.1. Safepoint không đồng nghĩa với GC pause

GC pause thường là một khoảng dừng ứng dụng gắn với pha thu gom bộ nhớ. Safepoint là cơ chế phối hợp để JVM có thể thực hiện công việc yêu cầu trạng thái thread an toàn.

Do đó:

- Có safepoint không có nghĩa lúc đó nhất thiết đang chạy GC.
- Một GC cycle có thể có nhiều pha concurrent và một hoặc nhiều pha cần safepoint.
- Một số safepoint ngắn có thể chỉ phục vụ cleanup hoặc VM operation không liên quan trực tiếp đến GC.
- Tổng thời gian safepoint và thời gian GC pause có thể liên quan hoặc chồng lấp; không cộng hai số một cách máy móc nếu chưa hiểu cách log đo chúng.

Tên operation trong log là manh mối quan trọng. Ví dụ, operation có tên gắn với GC gợi ý hoạt động collector; operation khác có thể liên quan cleanup, deoptimization hoặc một yêu cầu VM khác.

### 1.2. Safepoint và handshake khác nhau

Safepoint toàn cục yêu cầu các Java thread liên quan cùng đạt trạng thái an toàn. **Thread-local handshake** cho phép JVM yêu cầu một hành động hoặc quan sát trạng thái trên một thread cụ thể mà không cần dừng tất cả Java thread.

Handshake được dùng cho một số thao tác có thể hoàn thành theo phạm vi thread. Vì thế, không phải mọi công việc cần phối hợp với thread đều tạo một global safepoint.

Khi phân tích log, hãy nhớ rằng log safepoint không phải danh sách đầy đủ mọi handshake. Một thao tác handshake có thể không xuất hiện như một global safepoint event.

## 2. Vòng đời của một safepoint

Ở mức khái niệm, một global safepoint thường có các bước:

1. VM thread yêu cầu bắt đầu safepoint cho một VM operation.
2. JVM yêu cầu các Java thread đang chạy tiến tới trạng thái an toàn.
3. Các thread đạt safepoint hoặc ở trạng thái mà JVM đã biết là an toàn.
4. JVM thực hiện công việc cần safepoint, có thể gồm cleanup và VM operation.
5. JVM kết thúc safepoint, cho các Java thread tiếp tục.

~~~mermaid
flowchart TD
    A["VM operation cần global safepoint"] --> B["Yêu cầu các Java thread dừng an toàn"]
    B --> C["Thread đi tới safepoint poll / trạng thái an toàn"]
    C --> D{"Tất cả thread liên quan đã an toàn?"}
    D -- "Chưa" --> E["Tiếp tục chờ đồng bộ"]
    E --> C
    D -- "Rồi" --> F["Safepoint bắt đầu"]
    F --> G["Cleanup và VM operation"]
    G --> H["Safepoint kết thúc"]
    H --> I["Cho application thread tiếp tục"]
~~~

Đây là mô hình tổng quát. Chi tiết điều phối, số loại thread tham gia và cách ghi nhận thời gian thay đổi theo HotSpot version và operation.

### 2.1. Safepoint poll

HotSpot chèn hoặc sử dụng các điểm kiểm tra trong mã thực thi để thread có thể nhận biết yêu cầu safepoint. Trong mã đã biên dịch, các poll thường được đặt tại những vị trí phù hợp như method entry, loop backedge hoặc một số điểm chuyển điều khiển. Interpreter cũng có cơ chế phối hợp tương ứng.

Khi có yêu cầu safepoint, thread đi tới poll có thể nhận biết yêu cầu và chuyển sang trạng thái dừng an toàn. Vì vậy, một vòng lặp dài vẫn có thể phản hồi safepoint nếu mã được biên dịch có poll phù hợp.

Không nên kết luận rằng mọi vòng lặp dài đều chặn safepoint. Cần xét mã thực tế, compiler, native transition, trạng thái thread và phiên bản JVM.

### 2.2. Thread không ở trạng thái Java đang chạy

JVM không nhất thiết phải chờ mọi thread thực hiện cùng một poll trong Java code. Một số trạng thái như thread đang block ở thao tác được JVM quản lý hoặc đang ở native state có thể được xem là an toàn cho một số safepoint protocol. Khi thread quay lại Java, runtime có thể yêu cầu nó kiểm tra trạng thái trước khi tiếp tục.

JNI critical section và một số tương tác native đặc biệt có các ràng buộc riêng, nhất là với GC. Không nên gom mọi thread native thành một nguyên nhân gây safepoint delay; hãy kiểm tra trạng thái và API native cụ thể.

## 3. Hai khoảng thời gian quan trọng trong log

Log safepoint hiện đại của HotSpot thường tách thời gian thành hai phần lớn:

- **Reaching safepoint:** thời gian từ khi yêu cầu safepoint cho tới khi các thread liên quan đã dừng an toàn.
- **At safepoint:** thời gian JVM ở trong safepoint để thực hiện cleanup và VM operation.

Tổng thời gian thường được log là tổng hợp của các phần theo cách đo của phiên bản đó. Một số phiên bản hoặc mức log có thể in thêm thông tin về cleanup, VM operation, thời gian từ safepoint trước hoặc thống kê thread.

Ví dụ minh họa, không phải định dạng cố định cho mọi JDK:

~~~text
[info][safepoint] Safepoint "G1CollectForAllocation",
    Time since last: 125.000 ms,
    Reaching safepoint: 18.000 ms,
    At safepoint: 4.000 ms,
    Total: 22.000 ms
~~~

Trong ví dụ:

- Tên operation gợi ý safepoint được yêu cầu cho một hoạt động của G1.
- Reaching safepoint mất 18 ms.
- Công việc diễn ra sau khi đã tới safepoint mất 4 ms.
- Tổng khoảng dừng được log là 22 ms.

Nếu p99 latency tăng gần 22 ms ở cùng thời điểm, safepoint có thể là một phần nguyên nhân. Nhưng cần đối chiếu request timeline và những pause khác trước khi kết luận.

### 3.1. Reaching safepoint cao

Nếu reaching safepoint chiếm phần lớn tổng thời gian, câu hỏi chính là: thread nào mất nhiều thời gian để đạt trạng thái an toàn?

Các giả thuyết cần kiểm tra:

- Thread đang chạy trên CPU nhưng bị chậm do CPU quota hoặc OS scheduler.
- Máy hoặc container bị oversubscription, khiến một thread ít được cấp CPU.
- Một thread chạy đoạn code dài hoặc native transition đặc biệt làm việc phối hợp bị trì hoãn.
- Workload có nhiều thread hoạt động đồng thời và thời gian đồng bộ bị kéo dài.
- Một số tương tác JNI/JVMTI hoặc runtime làm thay đổi thời điểm thread có thể tham gia protocol.

Reaching cao không chứng minh GC làm việc lâu. GC operation thậm chí có thể rất ngắn sau khi JVM đã đưa mọi thread tới safepoint.

### 3.2. At safepoint cao

Nếu reaching ngắn nhưng at safepoint dài, các thread đã tới trạng thái an toàn tương đối nhanh; phần tốn thời gian nằm trong công việc VM thực hiện khi ứng dụng đã dừng.

Hãy kiểm tra:

- Tên safepoint operation.
- GC log cùng timestamp nếu operation liên quan GC.
- Cleanup task hoặc VM operation có thời lượng lớn.
- Heap size, live data, reference processing và các pha collector.
- Class unloading, deoptimization hoặc thao tác quản trị được thực hiện tại thời điểm đó.
- Các event JFR có cùng khoảng thời gian.

Không nên gọi mọi at-safepoint duration là “GC time”. Tên operation và log liên quan sẽ cho biết công việc cụ thể hơn.

### 3.3. Cả hai phần đều cao

Nếu reaching và at safepoint đều cao, có thể có hai vấn đề độc lập trong cùng một pause: thread mất thời gian tới safepoint, sau đó VM operation cũng tốn thời gian. Hãy xử lý từng phần riêng để tránh thay đổi GC tuning trong khi nguyên nhân đồng bộ thread mới là phần lớn độ trễ.

## 4. Bật unified logging cho safepoint

Từ JDK 9, HotSpot dùng unified logging. Cách cơ bản để ghi safepoint event:

~~~shell
java -Xlog:safepoint=info -jar service.jar
~~~

Để ghi ra file và thêm timestamp, uptime, level cùng tag:

~~~shell
java -Xlog:safepoint=info:file=safepoint.log:time,uptime,level,tags -jar service.jar
~~~

Có thể kết hợp với GC logging để đối chiếu:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

Nếu cần thông tin chi tiết hơn, có thể thử mức debug cho tag liên quan trên đúng HotSpot build:

~~~shell
java -Xlog:safepoint*=debug:file=safepoint-debug.log:time,uptime,level,tags -jar service.jar
~~~

Cú pháp tag và level được hỗ trợ có thể thay đổi theo phiên bản. Xem danh sách selector hợp lệ bằng:

~~~shell
java -Xlog:help
~~~

Mức debug/trace có thể tạo output lớn và làm thay đổi overhead. Bắt đầu từ info, chỉ tăng độ chi tiết khi cần trả lời một câu hỏi cụ thể, rồi giới hạn thời gian ghi log.

### 4.1. Dùng uptime để ghép sự kiện

Decorator `uptime` ghi thời gian kể từ lúc JVM khởi động; `time` ghi thời gian theo đồng hồ hệ thống. Uptime hữu ích khi ghép safepoint log với GC log, JFR hoặc metric đã ghi theo cùng tiến trình.

Nếu đồng hồ wall-clock bị điều chỉnh, khoảng cách giữa hai timestamp `time` có thể gây hiểu nhầm. Khi phân tích duration, ưu tiên duration do JVM ghi và ghép các nguồn theo uptime hoặc timeline của recording nếu có thể.

### 4.2. Ghi log mà không khởi động lại

Trên HotSpot hỗ trợ attach, có thể thay đổi cấu hình unified logging của tiến trình bằng `jcmd`. Kiểm tra cú pháp đúng với JDK đang chạy:

~~~shell
jcmd <pid> help VM.log
~~~

Một ví dụ cấu hình động thường dùng:

~~~shell
jcmd <pid> VM.log output=safepoint-live.log what=safepoint=info decorators=time,uptime,level,tags
~~~

Lệnh và selector phải được xác nhận bằng `jcmd <pid> help VM.log` trên runtime đích. Quyền attach, chính sách container và bảo mật có thể ngăn việc điều khiển tiến trình từ bên ngoài. Nếu không thể attach, cấu hình log lúc khởi động là lựa chọn dễ tái lập hơn.

## 5. Đọc tên operation và thời gian trong log

Tên operation cho biết VM đang làm gì khi yêu cầu safepoint. Ví dụ tên có thể gắn với GC, cleanup, deoptimization hoặc một thao tác runtime. Tên chính xác phụ thuộc phiên bản HotSpot và collector.

Khi đọc một dòng, tách thông tin thành các câu hỏi:

| Trường thông tin | Câu hỏi cần trả lời |
|---|---|
| Timestamp / uptime | Pause xảy ra lúc nào trong vòng đời tiến trình? |
| Tên safepoint operation | VM đang thực hiện loại công việc nào? |
| Time since last | Khoảng thời gian giữa các safepoint theo cách log đo; không phải thời gian pause hiện tại |
| Reaching safepoint | Mất bao lâu để các thread tới trạng thái an toàn? |
| At safepoint | VM operation và cleanup mất bao lâu khi thread đã dừng? |
| Total | Tổng duration được log cho safepoint đó là bao nhiêu? |
| Thread/statistics bổ sung | Có thread hoặc nhóm thread nào nổi bật trong việc đồng bộ không? |

Đừng dùng `Time since last` như duration của pause. Đây thường là khoảng thời gian giữa các safepoint, tức một khoảng hoạt động ứng dụng giữa hai lần dừng.

### 5.1. Ví dụ A: synchronization delay chiếm ưu thế

~~~text
Safepoint "SomeVMOperation",
    Time since last: 80.000 ms,
    Reaching safepoint: 45.000 ms,
    At safepoint: 2.000 ms,
    Total: 47.000 ms
~~~

Diễn giải:

- Tổng thời gian là 47 ms.
- Chỉ 2 ms nằm trong safepoint operation.
- 45 ms được dùng để đưa các thread tới trạng thái an toàn.

Hướng điều tra đầu tiên là CPU scheduling, thread hoạt động lâu, container throttling và các thread chậm phản hồi poll. Tuning GC pause target sẽ không trực tiếp sửa phần 45 ms này nếu VM operation không phải GC bottleneck.

### 5.2. Ví dụ B: VM operation chiếm ưu thế

~~~text
Safepoint "G1CollectForAllocation",
    Time since last: 60.000 ms,
    Reaching safepoint: 1.000 ms,
    At safepoint: 35.000 ms,
    Total: 36.000 ms
~~~

Diễn giải:

- Thread tới safepoint nhanh.
- Phần lớn pause nằm trong operation liên quan GC.
- Cần đối chiếu GC phase, allocation pressure, live set, reference processing và collector metrics.

Ở tình huống này, tăng CPU quota có thể không phải giải pháp chính nếu GC operation bị giới hạn bởi lượng dữ liệu phải xử lý hoặc cấu hình heap.

### 5.3. Ví dụ C: nhiều safepoint ngắn

~~~text
Safepoint "Cleanup", ... Total: 0.300 ms
Safepoint "Cleanup", ... Total: 0.250 ms
Safepoint "G1CollectForAllocation", ... Total: 4.800 ms
~~~

Một số lượng lớn safepoint ngắn không nhất thiết gây vấn đề. Hãy tính tổng thời gian dừng, tần suất và ảnh hưởng tới tail latency. Một pause 5 ms xuất hiện rất thường xuyên có thể quan trọng hơn một pause 40 ms hiếm gặp, tùy SLA và phân phối request.

## 6. Tìm thread làm chậm reaching safepoint

Log safepoint cho biết thời gian đồng bộ, nhưng không phải lúc nào cũng chỉ rõ thread gây trễ. Cần kết hợp nhiều nguồn bằng chứng.

### 6.1. Thread dump

Có thể lấy thread dump bằng:

~~~shell
jcmd <pid> Thread.print -l
~~~

Thread dump cho thấy stack và trạng thái thread tại thời điểm lấy snapshot. Nó có thể giúp nhận diện:

- Thread đang chạy một hot loop hoặc method dài.
- Thread đang block trong native/JNI call.
- Thread đang chờ monitor hoặc condition.
- Thread đang park trong queue.
- Thread thuộc pool nào và công việc ứng dụng nào đang thực hiện.

Tuy nhiên, thread dump là snapshot và lệnh lấy dump cũng cần tương tác với JVM. Nếu safepoint đang bị trì hoãn, chính lệnh chẩn đoán có thể mất thời gian hoặc không phản ánh đúng thời điểm pause ban đầu. Không nên giả định một thread dump lấy sau pause sẽ xác định được thread chậm ở pause trước.

### 6.2. JFR execution samples và thread CPU

Java Flight Recorder có thể ghi execution samples, thread CPU load và các event liên quan safepoint nếu JDK cùng recording settings hỗ trợ. Các mẫu stack trong giai đoạn gần pause có thể chỉ ra code path đang tiêu thụ CPU.

Cần phân biệt:

- **CPU-bound thread:** thực sự dùng CPU trong khoảng thời gian đó.
- **Runnable nhưng không được scheduler cấp CPU:** có thể bị throttling hoặc tranh chấp CPU.
- **Blocked/waiting thread:** thường không tiêu thụ CPU nhưng có thể liên quan đến logic ứng dụng hoặc trạng thái runtime.
- **Native thread:** cần hiểu trạng thái native và API đang gọi.

JFR sampling không phải bản ghi mọi instruction. Nếu pause rất ngắn, sampling có thể không bắt được stack có liên quan; hãy ghép với log và metrics hệ điều hành.

### 6.3. CPU quota và scheduler

Trong container, JVM có thể nhìn thấy số CPU khác với số CPU mà workload thực sự được phép sử dụng. Ví dụ, máy host có nhiều core nhưng container chỉ có quota tương đương một core.

Khi safepoint request xuất hiện, một thread ít được cấp CPU có thể chậm đi tới poll. Các chỉ số cần kiểm tra:

- CPU usage và throttling của container.
- Cgroup CPU quota/cpuset theo runtime container.
- Run queue và CPU saturation trên host.
- Số application thread runnable.
- Thời điểm safepoint sync trùng với burst traffic hoặc compilation.

Trên Linux có thể dùng các công cụ như `pidstat`, `top -H`, cgroup metrics và container metrics. Trên Windows, dùng Performance Monitor, Resource Monitor hoặc Windows Performance Recorder/Analyzer để kiểm tra CPU scheduling và thread activity.

Một CPU spike không tự chứng minh safepoint sync là nguyên nhân. Cần xem thời điểm spike có trùng với reaching duration và thread nào đang dùng hoặc chờ CPU.

## 7. Handshake và giới hạn của log safepoint

Một số thao tác chỉ cần phối hợp với một thread. HotSpot có thể dùng thread-local handshake thay vì yêu cầu global safepoint. Cơ chế này giảm phạm vi dừng và có thể tránh việc làm gián đoạn toàn bộ ứng dụng.

Điều đó có hai hệ quả khi đọc log:

1. Không thấy global safepoint không có nghĩa JVM không thực hiện bất kỳ thao tác phối hợp thread nào.
2. Một thao tác thread-local handshake không nên được cộng vào tổng safepoint pause nếu log đang đo global safepoint.

Handshake cũng cần thread mục tiêu phản hồi ở một trạng thái phù hợp, nhưng phạm vi và protocol khác với việc chờ tất cả Java thread. Chi tiết implementation và công cụ quan sát thay đổi theo JDK.

Nếu một thao tác chẩn đoán hoặc runtime được cho là chỉ dùng handshake, hãy xem tài liệu của API/JDK và event JFR tương ứng. Không suy ra handshake từ một dòng safepoint chỉ vì hai cơ chế đều liên quan đến thread coordination.

## 8. Ghép safepoint log với GC log

Nếu operation có liên quan GC, cần ghép safepoint và GC event theo timestamp/uptime.

Bật cả hai nhóm log:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

Quy trình đọc:

1. Tìm safepoint có total duration lớn.
2. Đọc tên operation.
3. Tìm GC event có timestamp hoặc uptime tương ứng.
4. Xác định GC phase nào nằm trong khoảng pause.
5. So sánh reaching với at-safepoint duration.
6. Nếu at-safepoint cao, đi sâu vào GC phase và heap metrics.
7. Nếu reaching cao, chuyển trọng tâm sang thread coordination và CPU scheduling.

Một số log GC có thể ghi pause duration riêng. Safepoint log cũng có thể ghi tổng thời gian dừng liên quan. Hai số không nhất thiết là hai khoảng độc lập để cộng lại; hãy hiểu semantics từng dòng trong phiên bản JDK cụ thể.

### 8.1. Phân biệt thời gian ứng dụng chạy và thời gian dừng

Một chuỗi log có thể cho thấy:

- Ứng dụng chạy trong một khoảng dài.
- Safepoint bắt đầu và thread synchronization diễn ra.
- VM operation thực hiện GC.
- Ứng dụng tiếp tục.

Khoảng `Time since last` thường giúp hiểu thời gian giữa hai safepoint, còn `Total` mô tả duration của lần dừng hiện tại. Đừng nhầm hai khoảng này khi tính tỷ lệ thời gian ứng dụng bị dừng.

## 9. JFR: xem safepoint trong timeline

JFR giúp đặt safepoint cạnh các sự kiện runtime khác như GC, thread CPU, compilation và deoptimization. Event cụ thể phụ thuộc JDK và recording configuration. Trên các HotSpot build hỗ trợ, có thể gặp những event như:

- `jdk.SafepointBegin`
- `jdk.SafepointStateSynchronization`
- `jdk.SafepointCleanup`
- `jdk.SafepointEnd`
- Các event GC phase, thread CPU load và execution sample.

Không phải mọi event đều có trong mọi phiên bản hoặc được bật trong mọi profile. Hãy xem metadata của recording trước khi viết script dựa trên một tên event.

Bắt đầu recording:

~~~shell
jcmd <pid> JFR.start name=safepoint-analysis settings=profile duration=120s filename=safepoint-analysis.jfr
~~~

Sau khi recording hoàn tất:

~~~shell
jfr summary safepoint-analysis.jfr
jfr metadata safepoint-analysis.jfr
~~~

Nếu event cần thiết có trong metadata, có thể in event cụ thể:

~~~shell
jfr print --events jdk.SafepointBegin,jdk.SafepointStateSynchronization,jdk.SafepointCleanup,jdk.SafepointEnd safepoint-analysis.jfr
~~~

Nếu tên event không được hỗ trợ, dùng metadata để tìm event tương đương của JDK đang chạy. Đừng giả định mọi profile mặc định ghi đầy đủ chi tiết synchronization hoặc cleanup.

### 9.1. Câu hỏi JFR có thể giúp trả lời

- Safepoint xảy ra lúc nào và kéo dài bao lâu?
- Event nào cùng thời điểm với GC hoặc deoptimization?
- CPU load của tiến trình/thread thay đổi ra sao?
- Thread nào đang tiêu thụ CPU trong giai đoạn trước pause?
- Có compilation burst hoặc GC activity gần thời điểm latency spike không?
- Safepoint dài là sự kiện đơn lẻ hay lặp lại theo chu kỳ?

JFR cung cấp bằng chứng theo thời gian, nhưng không thay thế hiểu biết về safepoint log và trạng thái thread. Nếu event chỉ ghi thời lượng tổng, cần thêm log hoặc diagnostic detail để phân biệt synchronization với VM operation.

## 10. Các nguyên nhân thường gặp của safepoint delay

Không có một nguyên nhân duy nhất cho mọi reaching delay. Một số nhóm nguyên nhân đáng kiểm tra:

| Nhóm | Dấu hiệu cần tìm | Hướng xác minh |
|---|---|---|
| CPU saturation | Reaching tăng cùng CPU usage cao | CPU per-thread, quota, scheduler, run queue |
| Container throttling | Thread runnable nhưng tiến trình bị throttled | Cgroup CPU throttling metrics và quota |
| Thread thực thi lâu | Một số stack hoạt động dài trong giai đoạn sync | JFR samples, thread dump gần thời điểm |
| Native/JNI interaction | Thread đi qua native code hoặc critical region | Stack, native library, JNI contract |
| Quá nhiều thread | Nhiều thread cần phối hợp và scheduler overhead cao | Thread count, pool sizing, thread dump |
| VM operation dài | At-safepoint cao | Operation name, GC phase, JFR và runtime logs |
| GC workload nặng | Operation gắn GC, pha GC chiếm thời gian | GC log, live set, allocation và reference processing |
| Tooling/agent | Safepoint trùng class redefine, heap inspection hoặc agent activity | Lịch chạy agent, profiler, JVMTI và thao tác quản trị |

Đây là các giả thuyết để kiểm tra, không phải kết luận tự động từ một dòng log.

### 10.1. Safepoint delay không nhất thiết do thread giữ lock

Một thread giữ monitor lâu có thể làm thread khác ở trạng thái BLOCKED, nhưng monitor ownership tự nó không đồng nghĩa thread owner sẽ ngăn safepoint. Thread blocked trong monitor thường không tiếp tục chạy Java instructions và có thể được JVM xem là an toàn.

Nếu reaching safepoint cao, đừng chỉ tìm monitor contention. Kiểm tra thread thực sự chưa tới safe state, CPU scheduling và native transition. Nếu at-safepoint operation dài, monitor có thể hoàn toàn không liên quan.

### 10.2. Native method không phải lúc nào cũng là thủ phạm

Thread đang ở native state thường được runtime xử lý như một trạng thái có thể phối hợp với safepoint; khi quay lại Java, thread phải tuân thủ protocol. Tuy nhiên, native code có thể liên quan nếu dùng JNI critical region, giữ tài nguyên runtime đặc biệt hoặc có hành vi làm chậm một VM operation cụ thể.

Hãy xác định native API và trạng thái thread thay vì kết luận rằng mọi native method đều làm safepoint bị treo.

## 11. Phân tích một ví dụ thực tế

Giả sử service chạy trong container, p99 tăng từ 40 ms lên 110 ms khi traffic tăng. Log có một safepoint:

~~~text
Safepoint "G1CollectForAllocation",
    Time since last: 210.000 ms,
    Reaching safepoint: 72.000 ms,
    At safepoint: 6.000 ms,
    Total: 78.000 ms
~~~

Cách đọc:

- Safepoint operation có liên quan đến G1.
- 72 ms dùng để đưa thread tới trạng thái an toàn.
- GC/VM work trong safepoint mất 6 ms.
- Tổng pause là 78 ms.

Nếu chỉ nhìn tên G1, có thể vội vàng tăng heap hoặc đổi collector. Nhưng phần lớn pause ở đây là reaching safepoint, không phải công việc GC trong safepoint.

Một hướng điều tra hợp lý:

1. Ghép uptime của log với p99 latency và CPU throttling metrics.
2. Kiểm tra container có bị giới hạn CPU trong khoảng 72 ms đó không.
3. Xem JFR execution samples và thread CPU load gần thời điểm safepoint.
4. Lấy thread dump trong lần tái hiện tiếp theo nếu có thể, nhưng không giả định dump sau sự kiện sẽ tái dựng chính xác thread đã chậm.
5. Kiểm tra thread count và workload có tạo quá nhiều runnable threads hay không.
6. Nếu CPU quota là giới hạn, thử tăng quota hoặc giảm CPU demand trong staging.
7. Chạy lại cùng tải và so sánh reaching duration, at-safepoint duration và p99.

Nếu sau điều chỉnh reaching giảm từ 72 ms xuống 5 ms nhưng at-safepoint vẫn 6 ms, dữ liệu hỗ trợ giả thuyết CPU coordination là phần lớn nguyên nhân trước đó.

Ngược lại, nếu reaching chỉ 2 ms và at-safepoint là 76 ms, cần đi sâu vào GC/VM operation thay vì CPU scheduling của application thread.

## 12. Đọc nhiều mẫu thay vì một dòng bất thường

Một safepoint dài đơn lẻ có thể trùng với sự kiện hiếm, như class redefinition hoặc một hoạt động quản trị. Để đánh giá ảnh hưởng vận hành, hãy tổng hợp:

- Số safepoint trong cửa sổ quan sát.
- Tổng thời gian dừng.
- p50, p95, p99 và max duration.
- Phân phối reaching so với at-safepoint.
- Operation name thường xuất hiện ở các pause dài.
- Tương quan với request latency, throughput và CPU.
- Tương quan với GC phase, allocation rate và live set.

Ví dụ bảng tổng hợp:

| Operation | Số lần | p95 total | Max total | Phần chiếm ưu thế |
|---|---:|---:|---:|---|
| GC allocation | 120 | 8 ms | 78 ms | Reaching |
| Cleanup | 900 | 0,5 ms | 2 ms | At safepoint |
| Deoptimization | 8 | 3 ms | 12 ms | At safepoint |

Các số trong bảng chỉ minh họa cách tổ chức phân tích. Khi làm báo cáo thực tế, hãy dùng số liệu lấy từ đúng log, cùng đơn vị thời gian và cửa sổ quan sát.

Một hệ thống có nhiều safepoint ngắn có thể vẫn đáp ứng SLA. Ngược lại, một pause hiếm nhưng dài có thể gây timeout cho request hoặc làm consumer lag. Đánh giá theo latency distribution và yêu cầu dịch vụ, không chỉ theo max pause.

## 13. Quy trình chẩn đoán có thể lặp lại

Khi nghi ngờ safepoint gây trễ, hãy đi theo trình tự:

1. **Ghi nhận runtime:** JDK vendor/version, build, collector, heap size, CPU quota và số thread.
2. **Bật log:** dùng `-Xlog:safepoint=info`; ghép GC log nếu cần.
3. **Tái hiện trong cửa sổ đủ dài:** thu log cùng request latency và CPU metrics.
4. **Xếp hạng pause:** tìm total duration lớn và tần suất xuất hiện.
5. **Tách hai phần:** reaching safepoint hay at safepoint chiếm ưu thế?
6. **Đọc operation name:** xác định loại VM operation trước khi chọn hướng điều tra.
7. **Nếu reaching cao:** xem CPU scheduling, throttling, runnable thread, native/JNI state và JFR samples.
8. **Nếu at-safepoint cao:** xem GC phase, cleanup, deoptimization hoặc thao tác VM tương ứng.
9. **Đối chiếu JFR:** xác minh timeline, thread CPU và sự kiện liên quan.
10. **Thử một thay đổi có mục tiêu:** chỉ thay CPU quota, workload, collector hoặc cấu hình liên quan khi dữ liệu hỗ trợ giả thuyết.
11. **Đo lại:** so sánh cùng tải, cùng JDK và cùng cửa sổ quan sát; kiểm tra p95/p99, total pause và từng thành phần.
12. **Lưu bằng chứng:** giữ log, JFR, cờ JVM và mô tả tải để có thể tái lập.

Không nên bật trace dài hạn trên production mà không ước lượng overhead và dung lượng log. Bắt đầu bằng mức info, thu một cửa sổ đại diện, sau đó tăng chi tiết khi cần.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi safepoint đều là GC pause | Safepoint phục vụ nhiều loại VM operation, không chỉ GC |
| GC concurrent không bao giờ có safepoint | Collector concurrent vẫn có thể cần một số pha dừng ngắn |
| Reaching safepoint là thời gian GC làm việc | Đây là thời gian phối hợp thread để tới trạng thái an toàn |
| At safepoint luôn là thời gian GC | Nó bao gồm cleanup và VM operation, có thể không phải GC |
| Time since last là duration của pause | Đây là khoảng thời gian giữa các safepoint theo cách log đo |
| Safepoint log cho biết đầy đủ mọi handshake | Handshake thread-local không nhất thiết là global safepoint event |
| Thread BLOCKED giữ monitor luôn làm safepoint chậm | Cần xác định thread chưa tới safe state; monitor contention là vấn đề khác |
| Native method luôn ngăn safepoint | Native state thường có protocol riêng; JNI critical và API đặc biệt cần xem riêng |
| Một thread dump sau pause xác định chính xác thread gây trễ | Thread dump là snapshot, có thể không còn phản ánh trạng thái tại thời điểm pause |
| Một safepoint dài chứng minh phải đổi GC | Cần tách reaching và at-safepoint, đọc operation và ghép các nguồn dữ liệu |
| Cộng GC pause với safepoint total luôn cho tổng dừng đúng | Các khoảng đo có thể chồng lấp; phải hiểu semantics từng log |

## 15. Ghi nhớ

- Safepoint là trạng thái phối hợp để JVM thực hiện công việc cần trạng thái thread nhất quán.
- Global safepoint và thread-local handshake có phạm vi khác nhau; log safepoint không ghi mọi handshake.
- Safepoint không đồng nghĩa với GC pause; nhiều VM operation khác cũng có thể cần safepoint.
- Reaching safepoint đo thời gian đưa thread tới trạng thái an toàn; at safepoint đo thời gian cleanup/VM operation theo log của runtime.
- Nếu reaching cao, kiểm tra CPU scheduling, quota, runnable threads và native/JNI protocol.
- Nếu at-safepoint cao, kiểm tra operation name, GC phase, cleanup, deoptimization hoặc thao tác VM.
- Time since last không phải duration của pause hiện tại.
- Dùng unified logging `-Xlog:safepoint=info`, kết hợp GC log và JFR để ghép timeline.
- Thread dump là snapshot; lấy gần thời điểm tái hiện và đối chiếu nhiều nguồn.
- Đánh giá pause theo tần suất, p95/p99, tổng thời gian dừng và ảnh hưởng tới SLA.
- Chỉ tuning sau khi đã xác định phần gây trễ và xác minh bằng phép đo trước/sau.

Khi một safepoint làm request chậm, hãy tách thời gian chờ thread tới safepoint khỏi thời gian VM thực hiện operation. Hai phần này dẫn tới hai hướng điều tra khác nhau; log, JFR, thread dump và CPU metrics khi được ghép theo cùng timeline sẽ giúp tìm đúng nguồn gây trễ.

