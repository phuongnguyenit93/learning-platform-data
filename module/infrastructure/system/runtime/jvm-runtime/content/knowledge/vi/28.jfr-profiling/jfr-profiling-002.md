# Bắt đầu, lấy bản ghi và dừng ghi bằng công cụ được hỗ trợ

Java Flight Recorder (JFR) là hệ thống ghi nhận sự kiện của JVM và ứng dụng theo thời gian. Một recording có thể chứa sự kiện về garbage collection, allocation, CPU sampling, thread, lock contention, class loading, I/O và nhiều hoạt động runtime khác. JFR hữu ích khi cần tìm nguyên nhân của latency spike, CPU cao, allocation churn, GC pressure hoặc thread bị chặn mà log thông thường không thể hiện đủ chi tiết.

Để thu thập dữ liệu, người vận hành thường dùng `jcmd` gửi các diagnostic command tới JVM đang chạy. Các thao tác chính là bắt đầu recording, kiểm tra trạng thái, dump một bản ghi ra file và dừng recording. Tập lệnh cùng cú pháp phụ thuộc JDK/vendor và process đích; vì vậy phải khám phá trợ giúp trên chính JVM trước khi thực thi. Không giả định một command hoặc option có trên máy phát triển sẽ tồn tại trong production.

Bài học này hướng dẫn vòng đời recording từ lúc bắt đầu đến khi lưu file và dừng ghi, cách chọn settings, lấy snapshot trong khi recording vẫn tiếp tục, quản lý thời lượng/dung lượng, xác minh file và tránh các rủi ro về overhead, disk và dữ liệu nhạy cảm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích recording JFR lưu những loại sự kiện nào và dùng để trả lời câu hỏi gì.
2. Xác định đúng JVM process và xác nhận JFR command được hỗ trợ.
3. Tra cú pháp của `JFR.start`, `JFR.check`, `JFR.dump` và `JFR.stop`.
4. Chọn settings như `default`, `profile` hoặc file cấu hình JFC phù hợp.
5. Bắt đầu recording có thời lượng và đường dẫn output rõ ràng.
6. Kiểm tra recording đang chạy và xác định đúng recording theo tên/id.
7. Dump snapshot để lấy dữ liệu tại thời điểm hiện tại mà không nhất thiết dừng recording.
8. Dừng recording và lưu file cuối cùng.
9. Quản lý continuous recording, dung lượng, retention và disk repository.
10. Xác minh recording file và đọc summary/event bằng công cụ JFR.
11. Xử lý lỗi command, attach, output path và recording lifecycle.
12. Thu thập JFR có kiểm soát trong môi trường production.

## 1. JFR recording là gì?

### 1.1. Sự kiện được ghi theo thời gian

JFR ghi nhận các event do JVM, thư viện runtime hoặc ứng dụng phát ra. Mỗi event có thể có timestamp, duration, thread, stack trace và các trường dữ liệu tùy loại.

Các nhóm event thường hữu ích:

| Nhóm | Ví dụ dữ liệu | Câu hỏi có thể trả lời |
|---|---|---|
| Garbage collection | GC cycle, pause, phase | GC có trùng thời điểm latency tăng không? |
| Allocation | Object allocation, allocation sample | Class/method nào tạo nhiều object? |
| CPU | Execution sample, CPU load | Thread hoặc code path nào tiêu thụ CPU? |
| Thread | Thread start/end, park, sleep | Thread đang chạy, chờ hay bị block? |
| Lock | Monitor contention, thread park | Có lock nào gây chờ đợi dài? |
| Class loading | Class load/unload | Class loader hoặc class count có tăng bất thường? |
| I/O | File/socket I/O event tùy cấu hình | Có thao tác I/O chậm nào trùng incident? |
| Safepoint | Safepoint events tùy JDK | Pause đến từ VM operation hay thời gian đi tới safepoint? |

Danh sách event cụ thể phụ thuộc JDK, settings và event configuration. Không phải recording nào cũng chứa tất cả các nhóm trên.

### 1.2. Recording là một khoảng thời gian

Một recording có thời điểm bắt đầu, thời gian thu thập và thời điểm kết thúc. File JFR thường là dữ liệu nhị phân có thể phân tích bằng Java Mission Control (JMC) hoặc công cụ `jfr` trong JDK.

Recording không phải thread dump hay heap dump:

- Thread dump là snapshot trạng thái thread tại một thời điểm.
- Heap dump ghi object graph của heap tại một thời điểm.
- JFR là timeline của các event trong một khoảng thời gian.

Các loại dữ liệu có thể bổ sung cho nhau. Ví dụ, JFR chỉ ra allocation tăng trong khoảng incident; heap dump sau đó giúp xác định object nào đang được giữ lại.

### 1.3. Overhead thấp nhưng không bằng không

JFR được thiết kế để ghi nhận với overhead phù hợp cho quan sát runtime, nhưng chi phí phụ thuộc:

- Settings và event được bật.
- Tần suất event.
- Stack trace depth và sampling.
- Thời gian recording.
- Số thread và mức tải.
- Cách lưu recording trong memory hoặc disk.
- Loại event và JDK build.

Recording cấu hình chi tiết có thể tăng CPU, memory, disk I/O và kích thước file. Hãy chọn mức chi tiết theo câu hỏi chẩn đoán.

### 1.4. JFR và công cụ điều khiển

Trong quy trình phổ biến:

- `jcmd` gửi command tới JVM đích để bắt đầu, kiểm tra, dump hoặc dừng recording.
- `jfr` đọc, tóm tắt và in dữ liệu từ file recording.
- JMC cung cấp giao diện phân tích timeline, event, thread và nhiều view chuyên dụng.

Các công cụ phải tương thích với file/JDK và môi trường. Bài học tập trung vào điều khiển recording bằng command mà JVM đích thực sự hỗ trợ.

## 2. Khám phá JFR command trên JVM đích

### 2.1. Xác định đúng process

Liệt kê JVM process có thể nhìn thấy:

~~~bash
jcmd -l
~~~

Xác nhận PID với service, user, command line và môi trường/container. PID trong host có thể khác PID trong container namespace.

Nếu có nhiều JDK, kiểm tra đường dẫn tới `jcmd` đang chạy và JDK của target JVM. Công cụ không nhất thiết phải được lấy từ đúng thư mục cài đặt để mọi lệnh hoạt động, nhưng dùng toolchain tương thích giúp giảm khác biệt phiên bản.

### 2.2. Hỏi command set của target

Chạy trợ giúp tổng quát:

~~~bash
jcmd <pid> help
~~~

Kiểm tra xem JVM có công bố nhóm `JFR.*` hay không. Sau đó tra từng command cần dùng:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.dump
jcmd <pid> help JFR.stop
~~~

Không chạy lệnh chỉ vì thấy nó trong một runbook cũ. Nếu command không có trong danh sách của target, xác minh JDK/vendor/version và chọn phương thức diagnostics khác được hỗ trợ.

### 2.3. Vì sao command set có thể khác?

JFR availability và command syntax phụ thuộc:

- JDK major version và update/build.
- JDK vendor/distribution.
- JVM implementation.
- Platform và architecture.
- Tính năng runtime được đóng gói.
- Quyền attach và cấu hình bảo mật.
- Recording state hoặc prerequisite của JVM.

Một JVM có thể hỗ trợ JFR nhưng không hỗ trợ cùng option như một JVM khác. Help của process đích là nguồn xác nhận cú pháp tại thời điểm thực thi.

### 2.4. Đọc trợ giúp trước khi ghi

Với từng command, kiểm tra:

- Tên và ý nghĩa option.
- Giá trị mặc định.
- Option bắt buộc.
- Tên recording hoặc ID.
- Cách chỉ định filename.
- Đơn vị duration/maxage/maxsize.
- Hành vi khi recording đã tồn tại.
- Impact và điều kiện tiên quyết.

Nếu help không rõ, kiểm tra tài liệu đúng JDK/vendor hoặc thử trên staging trước. Không đoán option bằng cách sao chép syntax từ phiên bản khác.

## 3. Chọn settings trước khi bắt đầu

### 3.1. Settings quyết định event nào được ghi

JFR recording dùng một bộ cấu hình event, thường được gọi là recording settings hoặc JFC configuration. Settings ảnh hưởng event enablement, threshold, period, stack trace và mức độ chi tiết.

Một cấu hình nhẹ phù hợp cho quan sát tổng quát; một cấu hình chi tiết hơn có thể giúp tìm nguyên nhân sâu nhưng tăng overhead và dữ liệu tạo ra.

### 3.2. default và profile

Một số JDK cung cấp các cấu hình tích hợp có tên như `default` và `profile`:

- `default` thường được thiết kế để thu thập thông tin tổng quát với overhead thấp hơn.
- `profile` thường bật thêm hoặc ghi chi tiết hơn một số event hữu ích cho profiling.

Tên, nội dung và cách phân phối template phụ thuộc JDK. Hãy kiểm tra tài liệu của runtime và trợ giúp command. Không coi hai tên này là cam kết rằng mọi build đều có cùng event set.

### 3.3. Khi nào dùng default?

Cân nhắc `default` khi:

- Cần quan sát nền trong thời gian dài.
- Muốn có dữ liệu GC, thread và runtime cơ bản.
- Incident chưa được tái hiện rõ.
- Production có giới hạn overhead nghiêm ngặt.
- Cần continuous recording với retention giới hạn.

Đây là lựa chọn khởi đầu thường hợp lý, nhưng phải xác nhận event cần thiết có được bật trong template cụ thể.

### 3.4. Khi nào dùng profile?

Cân nhắc `profile` khi:

- Cần điều tra trong một khoảng ngắn.
- Muốn xem thêm allocation/CPU/lock detail.
- Có tải đại diện và thời gian ghi được giới hạn.
- Đã đánh giá CPU, memory và disk impact.

Không chạy profile recording kéo dài vô thời hạn nếu chưa đánh giá overhead và kích thước dữ liệu.

### 3.5. Dùng file JFC tùy chỉnh

Một file `.jfc` cho phép điều chỉnh event và threshold phù hợp câu hỏi cụ thể. Ví dụ có thể bật một event đang tắt, điều chỉnh threshold hoặc chọn stack trace cho event cần phân tích.

Tạo/cấu hình JFC bằng công cụ và quy trình được JDK hỗ trợ. Kiểm tra cấu hình trước khi đưa vào production. Không chỉnh trực tiếp file template hệ thống dùng chung nếu chưa quản lý version và rollback.

### 3.6. Gắn settings với câu hỏi

| Câu hỏi | Nhóm event cần cân nhắc |
|---|---|
| GC pause có gây latency spike? | Garbage collection, safepoint, thread scheduling |
| Allocation rate tăng ở đâu? | Allocation events/samples, execution samples |
| CPU cao do code nào? | CPU/execution sampling, thread state |
| Thread chờ lock nào? | Java monitor/lock contention, thread park |
| Class loading tăng? | Class loading/unloading, class loader activity |
| I/O chậm? | File/socket I/O events nếu runtime/settings hỗ trợ |

Không bật mọi event chỉ vì chúng có sẵn. Chọn event theo giả thuyết sẽ giúp recording dễ phân tích hơn.

## 4. Bắt đầu một recording có thời lượng

### 4.1. Cú pháp thường gặp

Trên các HotSpot JDK hỗ trợ command tương ứng, một dạng lệnh phổ biến là:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr
~~~

Ý nghĩa thường gặp:

- `name=incident`: đặt tên recording để kiểm tra/dump/stop.
- `settings=profile`: chọn recording settings.
- `duration=2m`: giới hạn thời gian ghi.
- `filename=/var/tmp/incident.jfr`: chỉ định file output khi recording hoàn tất theo semantics của command.

Đây là ví dụ syntax phổ biến, không phải cam kết cho mọi JDK. Trước khi chạy, dùng `jcmd <pid> help JFR.start` để xác nhận option, đơn vị thời gian và cách xử lý filename của target.

### 4.2. Đặt tên recording rõ ràng

Tên recording nên cho biết mục đích hoặc incident, ví dụ:

- `startup-check`.
- `cpu-investigation`.
- `gc-latency-2026-12-05`.
- `checkout-p99`.

Tránh tên chung như `test` khi có nhiều recording đồng thời. Tên giúp nhận diện recording trong `JFR.check`, `JFR.dump` và `JFR.stop`.

Không đưa thông tin nhạy cảm của người dùng hoặc credential vào tên recording.

### 4.3. Chọn duration có chủ đích

Recording ngắn phù hợp với incident đã xác định thời điểm. Recording dài hơn phù hợp để quan sát chu kỳ workload, nhưng cần giới hạn disk, retention và overhead.

Thời lượng phải đủ để bao phủ:

- Warm-up nếu đang đo startup/performance.
- Một hoặc nhiều chu kỳ GC liên quan.
- Khoảng trước, trong và sau incident.
- Một chu kỳ workload có tính đại diện.

Không đặt duration dài tùy tiện. Nếu cần ghi liên tục, dùng policy retention phù hợp thay vì tạo file không giới hạn.

### 4.4. Chọn output path

Dùng đường dẫn tuyệt đối có quyền ghi, đủ dung lượng và được phép lưu dữ liệu diagnostics. Ví dụ:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr
~~~

Trên Windows, có thể dùng path đơn giản:

~~~powershell
jcmd 24680 JFR.start name=incident settings=profile duration=2m filename=C:\temp\incident.jfr
~~~

Nếu đường dẫn có dấu cách hoặc ký tự đặc biệt, cách quote và parser option phụ thuộc shell/command parser. Kiểm tra help và thử trên môi trường tương đương; tránh path phức tạp trong incident nếu không cần.

### 4.5. Xác nhận recording đã bắt đầu

Sau khi command trả về thành công, kiểm tra trạng thái:

~~~bash
jcmd <pid> JFR.check
~~~

Nếu hỗ trợ, output có thể liệt kê tên/id recording, trạng thái, thời lượng và thông tin destination. Đối chiếu đúng tên recording đã tạo.

Một command start thành công không có nghĩa file đã hoàn tất; file có thể chỉ được ghi đầy đủ khi dump/stop hoặc khi duration kết thúc theo cách runtime xử lý.

## 5. Kiểm tra recording đang hoạt động

### 5.1. JFR.check

`JFR.check` dùng để xem recording hiện tại. Cú pháp cơ bản thường gặp:

~~~bash
jcmd <pid> JFR.check
~~~

Một số runtime hỗ trợ option bổ sung như verbose; chỉ dùng nếu help của target xác nhận.

Kiểm tra:

- Recording có xuất hiện không?
- Tên/id có đúng không?
- Recording đang running hay đã stopped?
- Có duration còn lại hoặc thông tin disk/setting không?
- Có nhiều recording cùng chạy không?

### 5.2. Vì sao cần kiểm tra?

Có thể recording không bắt đầu do:

- Command không được hỗ trợ.
- Option sai.
- Attach thất bại.
- Không đủ quyền.
- Recording name conflict hoặc trạng thái không phù hợp.
- Không thể tạo file output.
- JFR runtime/configuration không khả dụng.

Kiểm tra trạng thái ngay sau start giúp phát hiện lỗi sớm trước khi chờ incident xảy ra.

### 5.3. Theo dõi nhiều recording

Một JVM có thể có nhiều recording với mục đích khác nhau, tùy khả năng runtime. Cần phân biệt chúng bằng tên hoặc ID.

Trước khi dump/stop, xác nhận chính xác recording mục tiêu. Dừng nhầm một recording nền có thể làm mất dữ liệu của một workflow khác.

### 5.4. Ghi nhận thời điểm bắt đầu

Lưu timestamp của lệnh start và timezone. JFR event có timestamp riêng; timestamp bên ngoài giúp correlate với application log, alert, deployment và incident timeline.

## 6. Dump snapshot khi recording vẫn chạy

### 6.1. Dump khác stop

Một số JDK hỗ trợ `JFR.dump` để ghi dữ liệu recording hiện tại ra file mà không dừng recording. Đây là cách lấy snapshot tại thời điểm quan sát trong khi recording tiếp tục thu thập.

Cú pháp phổ biến:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr
~~~

Xác nhận option bằng:

~~~bash
jcmd <pid> help JFR.dump
~~~

### 6.2. Khi nào cần dump snapshot?

Dùng snapshot khi:

- Incident đang diễn ra và cần bảo toàn dữ liệu hiện có.
- Muốn lấy bản ghi trước khi thay đổi cấu hình hoặc restart.
- Cần xem dữ liệu tới thời điểm hiện tại rồi tiếp tục theo dõi.
- Muốn lưu một checkpoint để so sánh với snapshot sau đó.

Snapshot không nhất thiết kết thúc recording. Xác nhận trạng thái bằng `JFR.check` sau khi dump.

### 6.3. Tên file riêng cho từng snapshot

Dùng tên file có timestamp hoặc sequence để tránh ghi đè:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-20261205T101500.jfr
~~~

Đường dẫn và timestamp trên chỉ là ví dụ. Không dùng cùng filename cho nhiều snapshot nếu chưa hiểu hành vi overwrite của command và filesystem.

### 6.4. Snapshot không phải toàn bộ recording cuối cùng

Một dump ở thời điểm T chỉ chứa dữ liệu được ghi tới snapshot đó theo semantics của runtime. Recording có thể tiếp tục và thu thêm event sau T.

Khi dừng recording, hãy lưu bản cuối cùng với tên file khác hoặc theo policy đã xác định. Không nhầm snapshot giữa kỳ với recording hoàn chỉnh.

## 7. Dừng recording và lưu file cuối

### 7.1. JFR.stop

Khi đã thu thập đủ dữ liệu, dừng recording bằng command được target hỗ trợ:

~~~bash
jcmd <pid> help JFR.stop
jcmd <pid> JFR.stop name=incident filename=/var/tmp/incident-final.jfr
~~~

Cú pháp option và việc filename có bắt buộc hay không phụ thuộc runtime. Đọc help trước khi chạy.

### 7.2. Vì sao phải dừng?

Dừng recording giúp:

- Kết thúc việc thu thập event.
- Hoàn tất file output theo semantics của runtime.
- Giải phóng tài nguyên recording.
- Ngăn dữ liệu tiếp tục tăng không cần thiết.
- Chốt khoảng thời gian cần phân tích.

Nếu recording được cấu hình tự dừng sau duration, nó có thể đã hoàn tất trước khi bạn gọi `JFR.stop`. Kiểm tra trạng thái trước khi dừng để tránh thao tác vào recording không còn tồn tại.

### 7.3. Xác nhận recording đã dừng

Sau stop:

~~~bash
jcmd <pid> JFR.check
~~~

Xác nhận recording không còn ở trạng thái running hoặc đã biến mất khỏi danh sách theo cách runtime thể hiện. Nếu command báo không tìm thấy recording, kiểm tra xem nó đã tự dừng theo duration hay đã bị dừng trước đó.

### 7.4. Nếu recording tự kết thúc theo duration

Khi `duration` hết hạn, runtime có thể tự dừng recording và lưu file theo cấu hình đã cung cấp lúc start. Hành vi chính xác phụ thuộc JDK/command options.

Kiểm tra:

- Recording có còn running không?
- File output có tồn tại không?
- Kích thước file có hợp lý không?
- File có thể đọc bằng `jfr summary` không?

Đừng giả định thời gian đã hết đồng nghĩa file chắc chắn được lưu thành công.

### 7.5. Nếu cần giữ recording tiếp tục

Nếu muốn tiếp tục thu thập sau khi đã lấy snapshot, không gọi stop. Dùng dump theo help, kiểm tra trạng thái và đặt thời điểm dừng riêng.

## 8. Continuous recording và quản lý dung lượng

### 8.1. Recording liên tục

Một số workflow dùng recording kéo dài để bắt sự kiện khó tái hiện. Có thể cấu hình disk recording và giới hạn retention bằng option mà target hỗ trợ.

Ví dụ dạng option thường gặp:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m
~~~

Đây là ví dụ cho một số HotSpot JDK; xác nhận `disk`, `maxage` và `maxsize` trong help. Không giả định default hoặc đơn vị giống nhau giữa các bản.

### 8.2. maxage và maxsize

Nếu runtime hỗ trợ:

- `maxage` giới hạn tuổi dữ liệu recording được giữ lại.
- `maxsize` giới hạn dung lượng recording trên disk.

Các giới hạn này giúp recording liên tục không tăng vô hạn. Khi retention quay vòng, dữ liệu cũ có thể bị loại bỏ để nhường chỗ cho dữ liệu mới.

Chọn giới hạn đủ lớn để bao phủ khoảng trước incident cần điều tra, nhưng vẫn nằm trong disk budget.

### 8.3. Dump khi phát hiện incident

Với continuous recording, có thể giữ dữ liệu gần đây trong repository/ring buffer rồi dump khi alert xảy ra. Điều này giúp lưu lại khoảng thời gian trước khi người vận hành kịp phản ứng.

Cần xác minh cách runtime quản lý disk repository, file dump và retention. Một số cấu hình có thể tạo file khác với file output cuối; đọc help và thử trên staging.

### 8.4. Disk budget

Ước lượng dung lượng dựa trên:

- Settings.
- Event rate.
- Số thread.
- Stack trace.
- Duration/retention.
- Số recording đồng thời.
- Snapshot/dump được lưu riêng.
- Tần suất incident.

Đừng đặt maxsize chỉ theo một con số tùy ý. Theo dõi disk free và cảnh báo khi recording tiến gần giới hạn.

### 8.5. Tránh dump lặp lại quá dày

Mỗi dump có thể tạo file lớn và gây I/O. Trong incident, hãy định nghĩa tần suất snapshot và chỉ dump khi có lý do. Nếu cần chuỗi thời gian, dùng tên file có sequence/timestamp và giới hạn retention.

## 9. Xác minh và đọc file recording

### 9.1. Kiểm tra file trên filesystem

Sau dump/stop, xác nhận:

- File tồn tại tại đúng path.
- Kích thước lớn hơn 0.
- Timestamp phù hợp với incident.
- User/process có quyền ghi.
- File đã được flush/đóng theo kết quả command.

Không chỉ dựa vào thông báo thành công; hãy xác minh file thực tế.

### 9.2. jfr summary

Dùng công cụ `jfr` tương thích để xem summary:

~~~bash
jfr summary /var/tmp/incident-final.jfr
~~~

Summary thường hiển thị thời gian recording, số event và các loại event có trong file. Đây là bước kiểm tra nhanh xem file có đọc được và có dữ liệu mong đợi không.

### 9.3. In event cụ thể

Có thể lọc event:

~~~bash
jfr print --events jdk.GarbageCollection /var/tmp/incident-final.jfr
~~~

Tên event và option phụ thuộc JDK/file. Nếu event không xuất hiện, có thể event không được bật trong settings, không xảy ra trong recording hoặc tên event khác với runtime.

### 9.4. Java Mission Control

JMC có thể mở file JFR để phân tích:

- Timeline.
- GC pause và heap.
- Allocation.
- CPU samples.
- Thread/lock.
- I/O và event runtime.

Chọn view theo câu hỏi. Đừng chỉ nhìn dashboard tổng hợp mà bỏ qua event detail, timestamp và stack trace.

### 9.5. Kiểm tra dữ liệu trước khi kết luận

Một recording file hợp lệ không đồng nghĩa nó chứa event đủ để trả lời mọi câu hỏi. Kiểm tra:

- Khoảng thời gian có bao phủ incident không?
- Event cần thiết có được bật không?
- Có stack trace hay không?
- Có sampling gap hoặc recording bị dừng sớm không?
- Settings có đủ chi tiết nhưng vẫn nằm trong overhead budget không?

Nếu thiếu event, điều chỉnh settings và thu lại một recording mới có mục tiêu rõ ràng.

## 10. Quy trình hoàn chỉnh với jcmd

### 10.1. Recording ngắn theo incident

Quy trình minh họa:

~~~bash
# 1. Xác định JVM
jcmd -l

# 2. Khám phá command
jcmd <pid> help

# 3. Đọc trợ giúp riêng
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.stop

# 4. Bắt đầu recording theo cú pháp target hỗ trợ
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr

# 5. Kiểm tra trạng thái
jcmd <pid> JFR.check

# 6. Khi cần chốt sớm, dừng theo help của target
jcmd <pid> JFR.stop name=incident filename=/var/tmp/incident-final.jfr

# 7. Kiểm tra trạng thái và file
jcmd <pid> JFR.check
jfr summary /var/tmp/incident-final.jfr
~~~

Các command/option trên là mẫu thường gặp. Nếu recording tự kết thúc theo duration, bước stop có thể không còn cần thiết; xác minh trạng thái và output file trước khi chạy tiếp.

### 10.2. Continuous recording với snapshot

Một quy trình khác:

~~~bash
# Bắt đầu continuous recording nếu target hỗ trợ các option này
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m

# Kiểm tra recording
jcmd <pid> JFR.check

# Khi alert xảy ra, dump snapshot và tiếp tục ghi
jcmd <pid> JFR.dump name=continuous filename=/var/tmp/incident-snapshot.jfr

# Kiểm tra recording vẫn còn hoạt động
jcmd <pid> JFR.check

# Khi kết thúc điều tra, dừng và lưu bản cuối
jcmd <pid> JFR.stop name=continuous filename=/var/tmp/continuous-final.jfr
~~~

Đây là mẫu để hiểu vòng đời, không phải script chạy mù. Xác nhận command và option trên JVM đích; quản lý snapshot/final file để tránh ghi đè.

### 10.3. Chạy trong Windows PowerShell

Ví dụ với đường dẫn không có dấu cách:

~~~powershell
jcmd 24680 JFR.start name=incident settings=profile duration=2m filename=C:\temp\incident.jfr
jcmd 24680 JFR.check
jcmd 24680 JFR.stop name=incident filename=C:\temp\incident-final.jfr
jfr summary C:\temp\incident-final.jfr
~~~

Nếu path chứa dấu cách, quote theo cú pháp shell và parser mà công cụ sử dụng. Tốt nhất tạo thư mục output có tên đơn giản, quyền ghi rõ ràng và không chứa dữ liệu nhạy cảm ngoài phạm vi được phép.

## 11. Quyết định khi nào start, dump hay stop

| Nhu cầu | Hành động | Recording tiếp tục? |
|---|---|---|
| Bắt đầu thu thập | `JFR.start` | Bắt đầu |
| Kiểm tra trạng thái | `JFR.check` | Không thay đổi |
| Lấy snapshot hiện tại | `JFR.dump` | Thường tiếp tục |
| Kết thúc và lưu bản cuối | `JFR.stop` | Dừng |
| Hết duration đã đặt | Runtime tự kết thúc theo cấu hình | Không, nếu tự dừng thành công |

Hành vi chính xác phải được xác nhận bằng help của target JVM. Đặc biệt, filename và auto-dump behavior có thể khác giữa các JDK.

### 11.1. Chọn dump khi cần bảo toàn dữ liệu ngay

Nếu incident đang diễn ra và cần giữ lại dữ liệu hiện có, dump snapshot trước. Việc này có thể bảo toàn bằng chứng trước khi restart hoặc thay đổi cấu hình.

### 11.2. Chọn stop khi đã đủ dữ liệu

Khi đã bao phủ thời gian cần điều tra, stop recording để chốt dữ liệu và giải phóng tài nguyên recording.

### 11.3. Không stop recording của người khác

Nếu JVM có nhiều recording, xác định owner/mục đích trước khi dừng. Không dừng recording nền của observability hoặc workflow khác chỉ vì tên không quen thuộc.

## 12. Lỗi thường gặp và cách xử lý

### 12.1. Unknown diagnostic command

Nguyên nhân có thể:

- JDK target không hỗ trợ JFR command.
- Vendor/build khác.
- Sai PID.
- Command name không đúng.
- Tool và target runtime không tương thích.

Cách xử lý: chạy lại `jcmd <pid> help` trên đúng process, xác minh version/vendor và dùng công cụ/recording path được hỗ trợ.

### 12.2. Attach failed

Kiểm tra:

- User chạy tool có quyền attach không?
- PID có thuộc namespace hiện tại không?
- JVM có tắt dynamic attach không?
- Process có còn sống và phản hồi không?
- JDK/platform có hỗ trợ attach mechanism không?

Nếu attach bị tắt theo policy, dùng JFR startup options hoặc telemetry được cấu hình trước. Không tìm cách vượt cơ chế bảo vệ.

### 12.3. JFR.start báo lỗi settings

Kiểm tra tên settings có được runtime hỗ trợ không, file JFC có tồn tại và đọc được không, option có đúng syntax không. Tra `help JFR.start` và xác minh template theo JDK/vendor.

### 12.4. Recording không xuất hiện trong JFR.check

Có thể start thất bại, duration đã hết, recording đã stop, target PID sai hoặc tên/ID không đúng. Đọc output của start, kiểm tra lại command set và trạng thái process.

### 12.5. Không tìm thấy file output

Kiểm tra:

- Filename có được chỉ định đúng trong start/dump/stop không?
- Path có tuyệt đối và hợp lệ không?
- User có quyền ghi không?
- Filesystem có đủ dung lượng không?
- Recording đã hoàn tất dump chưa?
- Command có trả lỗi khi ghi file không?

Nếu command hỗ trợ dump riêng, có thể lấy snapshot tới một path đã xác minh, nhưng không lặp lại nhiều lần nếu disk đang thiếu.

### 12.6. File tồn tại nhưng không đọc được

Nguyên nhân có thể là file ghi chưa hoàn tất, bị cắt cụt, không phải JFR recording, lỗi I/O hoặc tool phân tích không tương thích. Kiểm tra exit status của command, file size và dùng `jfr summary` từ JDK phù hợp.

### 12.7. Recording quá lớn

Giảm duration, chọn settings nhẹ hơn, giảm event/stack detail hoặc đặt maxage/maxsize nếu target hỗ trợ. Kiểm tra số recording đồng thời và snapshot cũ chưa được dọn.

### 12.8. Recording có overhead lớn

So sánh settings, event rate và CPU trước/sau khi bật recording. Tắt event không cần thiết, rút ngắn thời gian hoặc dùng default settings. Không tắt toàn bộ JFR trước khi bảo toàn recording cần thiết.

### 12.9. JFR.stop báo không tìm thấy recording

Recording có thể đã tự kết thúc theo duration hoặc đã bị dừng. Chạy `JFR.check` và xác minh file output trước khi coi đây là lỗi mất dữ liệu.

## 13. Bảo mật và vận hành recording

### 13.1. JFR có thể chứa dữ liệu nhạy cảm

Tùy event và stack trace, recording có thể chứa:

- Class/package và tên method nội bộ.
- Thread name và thông tin runtime.
- URL, đường dẫn file hoặc thông tin kết nối.
- SQL hoặc dữ liệu đi kèm event tùy instrumentation.
- Application-defined event payload.
- Stack trace thể hiện cấu trúc hệ thống.

Không giả định JFR file luôn an toàn để chia sẻ công khai. Áp dụng quyền truy cập, encryption at rest, retention và quy trình chuyển giao dữ liệu phù hợp.

### 13.2. Giới hạn output và retention

Trước khi start, xác định:

- Thư mục lưu recording.
- Dung lượng trống.
- Quota hoặc giới hạn file.
- Quyền truy cập.
- Thời gian lưu.
- Cách xóa hoặc archive.
- Người được phép mở file.

Một recording lớn có thể làm đầy filesystem, ảnh hưởng log, database hoặc chính process đang chạy.

### 13.3. Tránh ghi nhiều recording profile đồng thời

Nhiều recording có thể làm tăng event processing, CPU, disk và memory. Hãy kiểm tra `JFR.check` trước khi start. Nếu một recording phù hợp đã tồn tại, cân nhắc dump snapshot thay vì tạo recording profile trùng lặp.

### 13.4. Tách dữ liệu điều tra và dữ liệu vận hành

Đặt tên file rõ ràng, ghi thời gian, service instance và mục đích. Không lưu recording trong thư mục tạm có thể bị xóa tự động trước khi phân tích. Không để recording vô thời hạn khi incident đã kết thúc.

### 13.5. Đánh giá impact theo môi trường

Một recording phù hợp ở staging có thể tạo event volume lớn hơn ở production do concurrency hoặc traffic. Thử settings trên tải đại diện và có giới hạn duration/retention.

## 14. Runbook và mẫu ghi nhận

### 14.1. Runbook start-dump-stop

Trình tự vận hành:

1. Xác định đúng process/PID.
2. Ghi JDK vendor/version và thời điểm.
3. Chạy `jcmd <pid> help`.
4. Tra `help` riêng cho start/check/dump/stop.
5. Chọn settings và duration theo mục tiêu.
6. Kiểm tra disk, output path, quyền và privacy.
7. Start recording.
8. Check trạng thái và tên/id.
9. Dump snapshot nếu cần giữ dữ liệu giữa kỳ.
10. Stop recording khi đã đủ dữ liệu.
11. Check trạng thái sau stop.
12. Xác minh file bằng filesystem và `jfr summary`.
13. Ghi lại command, exit status và file location.
14. Bảo vệ recording theo policy và bắt đầu phân tích.

### 14.2. Mẫu metadata recording

| Trường | Giá trị cần ghi |
|---|---|
| Service/instance | Service và instance được điều tra |
| PID/namespace | PID trong môi trường chạy |
| JDK | Vendor, version, build |
| Recording name/id | Tên hoặc ID từ JFR |
| Settings | default/profile/JFC và version |
| Start time | Timestamp, timezone |
| Duration | Thời gian dự kiến/thực tế |
| Dump time | Các snapshot giữa kỳ |
| Stop time | Thời điểm kết thúc |
| Output | Đường dẫn file và kích thước |
| Command | Lệnh đã chạy |
| Help verified | Thời điểm xác nhận syntax |
| Impact | CPU/disk/pause quan sát được |
| Purpose | Câu hỏi chẩn đoán |
| Retention | Chính sách lưu/xóa |

### 14.3. Tiêu chí hoàn tất thu thập

Recording collection được xem là hoàn tất khi:

- Đúng JVM process đã được xác nhận.
- Command và option được help của target xác nhận.
- Recording start được xác minh.
- Khoảng thời gian bao phủ incident.
- Snapshot/final file đã được lưu nếu cần.
- Recording đã stop hoặc tự kết thúc theo cấu hình.
- File tồn tại và đọc được bằng công cụ phù hợp.
- Output được lưu an toàn và có metadata.

## 15. Checklist trước và sau khi ghi JFR

### Trước khi start

- [ ] Đã xác định đúng PID/service instance.
- [ ] Đã kiểm tra JDK vendor/version.
- [ ] `JFR.start` xuất hiện trong help của target.
- [ ] Đã đọc `help JFR.start` và hiểu option.
- [ ] Settings phù hợp với câu hỏi chẩn đoán.
- [ ] Duration/retention có giới hạn.
- [ ] Disk có đủ dung lượng.
- [ ] Output path có quyền ghi.
- [ ] Privacy và access control đã được xem xét.
- [ ] Đã kiểm tra recording đang chạy để tránh trùng lặp.

### Trong khi ghi

- [ ] `JFR.check` xác nhận recording đúng tên/id.
- [ ] Theo dõi CPU, disk và memory impact.
- [ ] Ghi timestamp incident.
- [ ] Dump snapshot khi cần và dùng filename riêng.
- [ ] Không dừng recording của workflow khác.

### Khi kết thúc

- [ ] Đã đọc `help JFR.stop`.
- [ ] Đã stop đúng recording hoặc xác nhận tự kết thúc.
- [ ] `JFR.check` xác nhận trạng thái sau stop.
- [ ] File output tồn tại và có kích thước hợp lý.
- [ ] `jfr summary` đọc được file.
- [ ] Metadata, timestamp và command được lưu.
- [ ] File được bảo vệ theo policy retention/privacy.

## 16. Những nhầm lẫn cần tránh

1. **Cho rằng JFR là heap dump.** JFR là recording event theo thời gian; heap dump là snapshot object graph.
2. **Cho rằng JFR không có overhead.** Overhead phụ thuộc settings, event rate, stack trace và workload.
3. **Cho rằng mọi JDK hỗ trợ cùng JFR command.** Command/option phụ thuộc JDK, vendor, build và platform.
4. **Cho rằng jcmd -h liệt kê mọi JFR command của target.** Phải hỏi `jcmd <pid> help`.
5. **Cho rằng command đã được tài liệu hóa chắc chắn có trên process.** Xác nhận bằng help của JVM đích.
6. **Cho rằng JFR.start thành công nghĩa là file đã hoàn tất.** Recording có thể vẫn đang chạy; cần dump/stop hoặc chờ duration theo cấu hình.
7. **Cho rằng JFR.dump luôn dừng recording.** Dump thường lấy snapshot và recording tiếp tục; xác nhận bằng JFR.check.
8. **Cho rằng JFR.stop và JFR.dump giống nhau.** Một lệnh kết thúc recording; lệnh còn lại thường lưu snapshot trong khi tiếp tục.
9. **Cho rằng duration hết thì file chắc chắn tồn tại.** Phải kiểm tra trạng thái và xác minh file output.
10. **Cho rằng default/profile có nội dung giống nhau trên mọi JDK.** Template và event settings phụ thuộc runtime.
11. **Cho rằng profile luôn an toàn để chạy lâu dài.** Event detail có thể làm tăng overhead và file size.
12. **Cho rằng recording không cần giới hạn dung lượng.** Disk repository và output file có thể tăng đáng kể.
13. **Cho rằng JFR.check thay thế kiểm tra file.** Trạng thái recording và tính hợp lệ của file là hai bước khác nhau.
14. **Cho rằng JFR summary chứng minh đã thu đủ event cần thiết.** Cần kiểm tra event set và khoảng thời gian.
15. **Cho rằng stop recording sẽ dừng các recording khác.** Chỉ nhắm đúng tên/id đã xác nhận.
16. **Cho rằng attach failure luôn là lỗi JFR.** Có thể do quyền, PID namespace hoặc attach disabled.
17. **Cho rằng file JFR không chứa dữ liệu nhạy cảm.** Stack/event payload có thể lộ thông tin nội bộ.
18. **Cho rằng có thể ghi vào bất kỳ thư mục nào.** Cần quyền ghi, disk headroom và retention policy.
19. **Cho rằng một snapshot giữa kỳ là recording cuối cùng.** Dữ liệu có thể tiếp tục được thu sau snapshot.
20. **Cho rằng cần bật mọi event để chẩn đoán tốt.** Settings nên phục vụ một câu hỏi cụ thể và phù hợp overhead budget.

## Kết luận

Vòng đời JFR thường gồm bốn thao tác: start để bắt đầu thu thập, check để xác nhận recording, dump để lấy snapshot và stop để kết thúc/lưu bản cuối. Trên các runtime hỗ trợ, `jcmd` là công cụ phổ biến để điều khiển các thao tác này; `jfr` và JMC được dùng để kiểm tra, đọc và phân tích file.

Luôn xác định đúng PID, khám phá `jcmd <pid> help` và tra trợ giúp riêng cho từng JFR command trước khi chạy. Chọn settings theo câu hỏi và overhead budget, giới hạn duration/retention, kiểm tra disk/output path, rồi xác minh file bằng filesystem và `jfr summary`. Nếu cần snapshot giữa incident, dump với filename riêng và xác nhận recording vẫn tiếp tục.

JFR recording có giá trị khi khoảng thời gian, event set và metadata đủ để trả lời câu hỏi vận hành. Ghi lại JDK, command, settings, timestamp và output; bảo vệ file theo chính sách dữ liệu; tương quan event với GC log, application latency, CPU và thread metrics trước khi kết luận.
