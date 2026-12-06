# Lựa chọn cấu hình, ngưỡng, thời lượng và giới hạn dung lượng

Java Flight Recorder (JFR) thu thập các sự kiện của JVM và ứng dụng để phân tích CPU, allocation, garbage collection, thread contention và I/O. Một recording hữu ích cần có phạm vi rõ: ghi event nào, ghi chi tiết tới đâu, giữ dữ liệu bao lâu và dùng tối đa bao nhiêu bộ nhớ hoặc dung lượng đĩa.

Chọn cấu hình quá nhẹ có thể bỏ lỡ nguyên nhân sự cố. Chọn cấu hình quá chi tiết, bật stack trace cho quá nhiều event hoặc giữ recording quá lâu có thể tạo overhead và làm đầy storage. Cấu hình tốt bắt đầu từ câu hỏi cần trả lời, sau đó chọn event, threshold, sampling period, duration và retention tương ứng.

Bài học thuộc chương **JFR và hồ sơ thực thi** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào lựa chọn settings, ngưỡng sự kiện, thời lượng, chế độ disk/memory, giới hạn dung lượng và quy trình vận hành recording an toàn.

## 1. JFR recording gồm những gì?

JFR thu thập các event do JVM hoặc ứng dụng phát ra. Event có thể chứa timestamp, duration, thread, class/method, stack trace và các thuộc tính như allocation size, loại GC hoặc thông tin I/O.

| Khái niệm | Vai trò |
|---|---|
| Event | Sự kiện runtime hoặc ứng dụng được ghi nhận. |
| Event setting | Quy định event được bật, threshold, sampling period hoặc stack trace. |
| Recording | Phiên thu thập event theo settings và chính sách lưu trữ. |

Event có cấu trúc và metadata, khác với một dòng log text. Các nhóm thường gặp gồm CPU sampling, allocation, GC, heap summary, thread park, monitor contention, file/socket I/O, class loading, compilation và custom application events.

Tên event, field và setting phụ thuộc JDK. Không thấy event trong recording không chứng minh hoạt động đó không xảy ra: event có thể bị tắt, bị lọc bởi threshold hoặc không được runtime hỗ trợ.

Khi lưu recording để điều tra, ghi kèm JDK vendor/version, settings hoặc file JFC, thời điểm, workload và event đã được bật.

## 2. Chọn cấu hình có sẵn: default và profile

### 2.1 Default settings

Default hoặc default.jfc hướng tới quan sát nền với overhead thấp hơn, phù hợp cho continuous recording hoặc giữ rolling history trong production. Nó thường chọn lọc event chẩn đoán tổng quát như CPU, GC, thread và I/O. Default không có nghĩa là không tốn tài nguyên hoặc trả lời được mọi câu hỏi; hãy kiểm tra event thực tế trên JDK đang chạy.

### 2.2 Profile settings

Profile hoặc profile.jfc thường bật thêm event và chi tiết phục vụ điều tra sâu như allocation, lock contention, I/O hoặc stack trace. Dùng profile khi đã có giả thuyết, cần xác định call site hoặc phân tích cửa sổ ngắn trong load test/incident. Profile thường tạo nhiều dữ liệu hơn và có thể tăng overhead; không nên mặc định giữ vô thời hạn trên mọi instance.

| Tiêu chí | Default | Profile |
|---|---|---|
| Mục tiêu | Quan sát nền | Điều tra chi tiết |
| Event | Chọn lọc | Nhiều chi tiết hơn |
| Dung lượng | Thường thấp hơn | Có thể cao hơn |
| Overhead | Thường thấp | Phụ thuộc workload/settings |
| Thời gian | Dài hạn/rolling | Cửa sổ ngắn, có mục tiêu |

Không có một profile tối ưu cho mọi JDK. Kiểm tra JFC đi kèm runtime và thử trên tải đại diện.

## 3. Chọn event theo câu hỏi

Trước khi bật event, xác định câu hỏi:

- CPU cao: thread nào chạy nhiều và stack nào thường xuất hiện?
- Allocation tăng: class hoặc call path nào tạo object?
- GC pause dài: pha GC nào chiếm thời gian?
- Latency tăng: thread chờ monitor, park, socket hay file I/O?
- Throughput giảm: có contention hoặc downstream chậm không?

Chọn event tối thiểu có thể trả lời câu hỏi. Bật mọi event làm recording lớn nhưng không tự làm kết luận tốt hơn.

| Cơ chế | Ý nghĩa |
|---|---|
| Sampling period | Bao lâu lấy một mẫu. |
| Duration threshold | Chỉ ghi event kéo dài từ mức nào trở lên. |
| Enabled | Có thu event hay không. |
| Stack trace | Có ghi call stack tại event hay không. |

Execution sampling ước lượng các stack mà thread đang chạy. Sampling không trace mọi instruction và không phải phép đo CPU time tuyệt đối của từng method. Period quá dài có thể bỏ lỡ hoạt động ngắn; period quá ngắn tạo nhiều mẫu và tăng chi phí.

Allocation events giúp tìm nguồn tạo object, nhưng một số event dùng sampling/weight. Không coi số sample là tổng byte cấp phát nếu chưa hiểu semantics; đối chiếu với GC log, heap occupancy và allocation rate.

Event monitor/park có thể giúp tìm contention. Event file/socket có thể giúp tìm I/O chậm. Với các event duration, threshold cần thấp hơn vùng latency mà ta muốn phát hiện; nhiều lần chờ nhỏ vẫn có thể tích lũy thành bottleneck.

## 4. Threshold, period và stack trace

Threshold thường áp dụng cho event có duration: event chỉ được ghi khi thời lượng đạt ngưỡng theo semantics của event. Ví dụ cấu hình JFC:

~~~text
jdk.SocketRead#threshold=20ms
jdk.SocketWrite#threshold=20ms
jdk.JavaMonitorEnter#threshold=10ms
~~~

Đây là ví dụ cho event hỗ trợ threshold trên JDK tương ứng. Không phải event nào cũng có duration hoặc hỗ trợ setting này. Threshold 20 ms không có nghĩa cứ 20 ms JVM lấy một mẫu.

Period điều khiển sampling cho event hỗ trợ period, ví dụ:

~~~text
jdk.ExecutionSample#period=10ms
~~~

Period nhỏ hơn thường tạo nhiều mẫu hơn. Khi so sánh hai recording, phải ghi lại period vì độ phân giải khác nhau.

Stack trace giúp tìm call site:

~~~text
jdk.SocketRead#stackTrace=true
jdk.JavaMonitorEnter#stackTrace=true
~~~

Stack trace làm tăng kích thước và chi phí thu thập. Chỉ bật cho event cần xác định nguồn gọi. Threshold quá cao có thể loại bỏ tín hiệu: hàng nghìn lần đọc 5 ms có thể cộng thành latency lớn dù mỗi event dưới ngưỡng 20 ms.

## 5. Custom JFC settings

JFR dùng file JFC để mô tả event settings. JDK thường cung cấp default.jfc và profile.jfc. Tạo file riêng như slow-io.jfc hoặc allocation-investigation.jfc thay vì sửa file mặc định dùng chung.

Có thể tạo cấu hình mới bằng jfr configure:

~~~bash
jfr configure --input profile.jfc --output slow-io.jfc jdk.SocketRead#threshold=20ms jdk.SocketWrite#threshold=20ms jdk.JavaMonitorEnter#threshold=10ms
~~~

Cú pháp và event settings phụ thuộc JDK. Kiểm tra:

~~~bash
jfr configure --help
jfr metadata
~~~

Trước khi production, xác nhận event có trong JDK, kiểm tra enabled/threshold/period/stackTrace, tạo recording ngắn, xem jfr summary và jfr print, rồi đo CPU overhead, file size và latency.

## 6. Thời lượng và thời điểm bắt đầu

Recording có duration phù hợp cho một câu hỏi có cửa sổ rõ:

~~~bash
java -XX:StartFlightRecording=name=incident,settings=profile,duration=10m,filename=incident.jfr -jar service.jar
~~~

Ví dụ dùng profile trong 10 phút và lưu file. Có thể thêm delay để bắt đầu sau warm-up:

~~~bash
java -XX:StartFlightRecording=name=warm-profile,settings=profile,delay=2m,duration=8m,filename=warm-profile.jfr -jar service.jar
~~~

Kiểm tra cú pháp option trên đúng JDK bằng trợ giúp của StartFlightRecording hoặc tài liệu runtime.

Duration giới hạn thời gian recording chạy. Maxage giới hạn tuổi dữ liệu được giữ trong recording disk-backed có retention. Một continuous recording có thể chạy lâu nhưng chỉ giữ cửa sổ dữ liệu gần đây; recording duration 10 phút có thể lưu toàn bộ 10 phút nếu dung lượng cho phép.

Profile kéo dài có thể tạo file lớn, tăng I/O, overhead và thời gian giữ dữ liệu nhạy cảm. Quan sát nền dài hạn nên dùng settings nhẹ, retention có giới hạn và dump khi có điều kiện cần điều tra.

## 7. Disk recording và memory recording

### 7.1 Disk-backed

Disk recording ghi dữ liệu theo các chunk vào repository trên đĩa. Nó phù hợp với recording dài hạn, continuous recording và rolling history. Cần dung lượng, quyền ghi, cleanup và I/O phù hợp; filesystem đầy hoặc disk quota cạn có thể làm chunk/dump thất bại.

### 7.2 Memory recording

Với disk=false, recording được giữ trong bộ đệm memory của JFR thay vì ghi liên tục vào repository disk-backed:

~~~bash
jcmd <pid> JFR.start name=short-memory settings=default disk=false
~~~

Khi cần lưu, dùng JFR.dump để ghi snapshot ra file trước khi buffer bị ghi đè hoặc process kết thúc. Memory recording không có nghĩa là miễn phí; nó vẫn tiêu thụ memory của tiến trình và phù hợp hơn với cửa sổ ngắn.

| Nhu cầu | Lựa chọn |
|---|---|
| Continuous recording nhiều giờ | Disk-backed với retention |
| Ghi ngắn trong load test | Disk hoặc memory tùy môi trường |
| Không thể ghi file liên tục | Memory recording và dump có kiểm soát |
| Rolling history trước incident | Disk-backed continuous recording |

## 8. Giới hạn dung lượng và retention

### 8.1 maxsize

maxsize giới hạn dung lượng dữ liệu được giữ trong recording theo semantics của disk-backed recording trên JDK hỗ trợ:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxsize=512m
~~~

Khi recording liên tục vượt giới hạn, dữ liệu cũ có thể bị loại bỏ để duy trì cửa sổ trong phạm vi cấu hình. Đây không phải quota cho toàn bộ filesystem.

### 8.2 maxage

maxage giới hạn tuổi dữ liệu được giữ:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=6h
~~~

Dữ liệu cũ hơn cửa sổ retention có thể bị loại. Điều này hữu ích khi muốn giữ lịch sử vài giờ gần nhất.

### 8.3 Kết hợp giới hạn

~~~bash
jcmd <pid> JFR.start name=rolling settings=default disk=true maxage=6h maxsize=1g
~~~

Recording phải tuân thủ cả giới hạn tuổi và dung lượng. Nếu event volume cao, maxsize có thể làm cửa sổ thực tế ngắn hơn maxage. Không coi maxage=6h là cam kết luôn giữ đủ sáu giờ.

### 8.4 Ước lượng dung lượng

\[
S_{\text{ước tính}} \approx R_{\text{recording}} \times T
\]

Trong đó R_recording là tốc độ tăng dung lượng đo được và T là thời gian giữ dữ liệu. Nếu recording tăng trung bình 3 MiB/phút và cần giữ 2 giờ thì phần dữ liệu xấp xỉ 360 MiB. Cần cộng headroom cho peak event rate, chunk metadata, dump và bản copy.

Tính cả repository đang hoạt động, file dump, bản copy, các recording khác và logs. Nếu repository và dump nằm cùng volume, dung lượng có thể tăng đáng kể trong lúc dump/copy.

## 9. Continuous và bounded recording

Bounded recording có duration hoặc điểm dừng rõ, phù hợp reproduction, benchmark và profiling một batch:

~~~bash
jcmd <pid> JFR.start name=profile settings=profile duration=5m filename=/var/tmp/profile.jfr
~~~

Continuous recording chạy nền, thường dùng default settings và retention có giới hạn:

~~~bash
jcmd <pid> JFR.start name=baseline settings=default disk=true maxage=4h maxsize=768m
~~~

Khi alert phát hiện bất thường:

~~~bash
jcmd <pid> JFR.dump name=baseline filename=/var/recordings/baseline-incident.jfr
~~~

JFR.dump tạo snapshot; recording có thể tiếp tục chạy. Xác minh trạng thái bằng JFR.check.

Có thể dùng dumponexit với filename để lưu khi JVM thoát bình thường:

~~~bash
java -XX:StartFlightRecording=name=baseline,settings=default,filename=baseline.jfr,dumponexit=true -jar service.jar
~~~

Dumponexit không bảo đảm lưu được khi process bị kill -9, máy mất điện hoặc container bị terminate đột ngột trước shutdown path. Incident quan trọng nên dump chủ động khi process còn hoạt động.

## 10. Quản lý recording bằng jcmd

Liệt kê recording:

~~~bash
jcmd <pid> JFR.check
~~~

Bắt đầu recording:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=10m filename=/var/tmp/incident.jfr maxsize=512m
~~~

Kiểm tra cú pháp của JDK đang chạy:

~~~bash
jcmd <pid> help JFR.start
~~~

Dump snapshot:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr
~~~

Dừng recording:

~~~bash
jcmd <pid> JFR.stop name=incident
~~~

Nếu cần lưu file khi stop, dùng filename phù hợp theo cú pháp JFR.stop của JDK hoặc dump trước khi stop. Sau thao tác, kiểm tra exit code, chạy JFR.check, xác minh file tồn tại/kích thước lớn hơn 0 và chạy jfr summary. Không coi lệnh thành công là bằng chứng file có đủ event cần thiết.

## 11. Xác minh và phân tích file

Summary:

~~~bash
jfr summary incident.jfr
~~~

Summary cho biết metadata, khoảng thời gian và số lượng event theo loại. Dùng để xác nhận file đọc được và event count có hợp lý.

In event cụ thể:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection incident.jfr
~~~

Xem metadata:

~~~bash
jfr metadata
~~~

Java Mission Control (JMC) cung cấp các view CPU, allocation, GC, thread, lock và I/O. Dùng phiên bản tương thích với JDK/recording; giữ file gốc để có thể tái phân tích.

## 12. Overhead và cách kiểm soát

Overhead phụ thuộc số event, tần suất, sampling period, threshold, stack trace, payload, custom event, disk I/O, workload và JDK implementation. JFR thường được thiết kế cho overhead thấp nhưng không miễn phí.

Các cách kiểm soát:

- Chỉ bật event phục vụ câu hỏi.
- Tăng sampling period nếu có quá nhiều sample.
- Đặt threshold theo latency cần phát hiện.
- Chỉ bật stack trace nơi cần call site.
- Giới hạn duration hoặc retention.
- Dùng default cho continuous recording.
- Dùng profile ngắn khi incident.
- Theo dõi CPU, latency, disk throughput và recording size.

Không tắt event thiết yếu chỉ để giảm overhead. Nếu điều tra lock contention nhưng event monitor bị tắt hoặc threshold cao hơn thời gian chờ thực tế, recording không thể loại trừ lock contention.

## 13. Chọn cấu hình theo tình huống

| Mục tiêu | Settings gợi ý | Duration/retention | Lưu ý |
|---|---|---|---|
| Quan sát production nền | default | Continuous, maxage/maxsize | Giữ overhead và disk budget thấp. |
| CPU hotspot | profile/custom CPU | 2–10 phút | Xem execution samples và stack. |
| Allocation burst | Profile/custom allocation | 1–5 phút quanh peak | Hiểu sampling/weight. |
| Lock contention | Monitor/park events | 5–15 phút | Threshold thấp hơn vùng latency cần thấy. |
| I/O chậm | Socket/File events | 5–15 phút | Đối chiếu downstream latency. |
| GC pause | GC events và heap summary | Bao phủ trước/sau peak | Kết hợp GC logs. |
| Incident không biết trước | Default rolling recording | Vài giờ, có retention | Dump khi alert kích hoạt. |
| Startup/class loading | Custom class-loading events | Startup tới warm-up | Bật từ lúc process khởi động. |

Các thời lượng chỉ là điểm bắt đầu; điều chỉnh theo event rate, incident duration, SLA và storage budget.

## 14. Storage, container và bảo mật

Chọn filesystem có đủ dung lượng, quyền ghi và I/O phù hợp. Trong container, xác định recording nằm trên writable layer, ephemeral volume hay persistent volume. Writable layer có thể mất khi container restart; với incident quan trọng, chuyển file sang volume bền vững sau khi dump và xác minh.

Theo dõi free bytes, inode, quota và lỗi I/O. Không đặt maxsize bằng toàn bộ volume. Chừa chỗ cho application logs, GC logs, heap/core dumps, temporary files, recording dump và bản copy.

Với continuous recording, ngoài maxage/maxsize cần chính sách xóa file dump cũ, tên file có timestamp/service/instance, quyền file hạn chế và giám sát recording bị bỏ quên.

JFR có thể chứa class/method names, stack traces, thread names, file paths, socket endpoints, custom event fields và thông tin môi trường. Chỉ người được phép mới nên đọc/tải recording; mã hóa khi truyền/lưu nếu policy yêu cầu; đặt retention và kiểm tra custom event không ghi token, password hoặc payload riêng tư.

## 15. Quy trình lập cấu hình JFR

1. **Viết câu hỏi:** CPU, allocation, GC, lock, I/O hay startup?
2. **Chọn event tối thiểu:** bật event có thể trả lời câu hỏi.
3. **Chọn settings:** default cho continuous, profile/custom cho điều tra sâu.
4. **Chọn sampling period:** theo độ dài hoạt động và độ phân giải cần thiết.
5. **Chọn threshold:** theo SLA hoặc percentile latency cần phát hiện.
6. **Chọn stack trace:** chỉ nơi cần xác định call site.
7. **Chọn duration:** bounded cho reproduction, continuous cho rolling history.
8. **Chọn disk/memory:** theo thời gian giữ và giới hạn môi trường.
9. **Đặt maxage/maxsize:** trong disk budget và đủ cửa sổ incident.
10. **Chạy thử:** đo event rate, file growth, CPU overhead và latency.
11. **Xác minh:** jfr summary, event counts và timestamp.
12. **Triển khai có giám sát:** theo dõi repository, volume, recording state và cleanup.
13. **Dump khi cần:** trước khi dữ liệu bị xoay vòng hoặc process thoát.
14. **Ghi lại cấu hình:** JDK, JFC, flags, duration, retention và workload.

## 16. Ví dụ cấu hình hoàn chỉnh

### 16.1 Continuous recording nền

~~~bash
java -XX:StartFlightRecording=name=baseline,settings=default,disk=true,maxage=4h,maxsize=768m -jar service.jar
~~~

Khi có alert:

~~~bash
jcmd <pid> JFR.dump name=baseline filename=/var/recordings/baseline-incident.jfr
jfr summary /var/recordings/baseline-incident.jfr
~~~

### 16.2 Profile ngắn cho CPU và allocation

~~~bash
jcmd <pid> JFR.start name=cpu-allocation settings=profile duration=5m filename=/var/recordings/cpu-allocation.jfr maxsize=512m
~~~

Sau năm phút, kiểm tra recording và file. Nếu dừng sớm, dùng JFR.stop theo tên recording và xác minh file đầu ra.

### 16.3 Custom threshold cho I/O và contention

~~~bash
jfr configure --input profile.jfc --output slow-operations.jfc jdk.SocketRead#threshold=20ms jdk.SocketWrite#threshold=20ms jdk.JavaMonitorEnter#threshold=10ms
jcmd <pid> JFR.start name=slow-ops settings=/opt/app/jfr/slow-operations.jfc duration=10m filename=/var/recordings/slow-ops.jfr
~~~

Nếu event count bằng 0, kiểm tra event có được bật, workload có tạo event, threshold có quá cao và JFC có được load đúng hay không.

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| JFR luôn không có overhead. | Overhead phụ thuộc event, period, threshold, stack trace, disk I/O và workload. |
| Profile luôn tốt hơn default. | Profile chi tiết hơn nhưng có thể tốn tài nguyên; chọn theo câu hỏi. |
| Duration và maxage là một. | Duration giới hạn thời gian recording chạy; maxage giới hạn tuổi dữ liệu giữ. |
| Threshold là chu kỳ lấy mẫu. | Threshold lọc event theo duration; period điều khiển sampling. |
| Bật stack trace cho mọi event luôn tốt. | Stack trace có chi phí; bật có chọn lọc. |
| maxsize giới hạn toàn bộ filesystem. | Nó giới hạn dữ liệu recording; repository, dump và log khác vẫn cần dung lượng. |
| maxage=6h bảo đảm luôn có đủ sáu giờ. | maxsize/event volume có thể làm cửa sổ thực tế ngắn hơn. |
| Memory recording không dùng memory. | Nó dùng buffer memory của JFR và có giới hạn retention. |
| dumponexit bảo vệ dữ liệu khi process bị kill đột ngột. | Shutdown bất thường có thể không chạy cơ chế dump khi exit. |
| JFR file tồn tại nghĩa là recording đủ event. | Cần kiểm tra summary, event counts, thời gian và settings. |
| Không thấy event nghĩa là hoạt động không xảy ra. | Event có thể bị tắt, lọc bởi threshold hoặc không được hỗ trợ. |
| Một JFC dùng được giống nhau trên mọi JDK. | Event và setting phụ thuộc runtime; kiểm tra metadata và thử trên đúng JDK. |

## 18. Checklist trước khi bật JFR trong production

- Đã xác định câu hỏi cần điều tra và event cần thiết.
- Đã chọn default/profile/custom settings phù hợp.
- Đã xác minh event và setting tồn tại trên JDK production.
- Đã phân biệt threshold với sampling period.
- Đã chỉ bật stack trace cho event cần call site.
- Đã chọn duration hoặc continuous retention rõ ràng.
- Đã quyết định disk=true hay disk=false theo nhu cầu.
- Đã đặt maxage/maxsize trong disk budget.
- Đã dự trù repository, dump, logs và file copy.
- Đã kiểm tra quyền ghi, volume persistence và disk quota.
- Đã đo overhead và file growth trên workload đại diện.
- Đã có lệnh JFR.check/JFR.dump/JFR.stop và người chịu trách nhiệm.
- Đã xác minh recording bằng jfr summary/print.
- Đã bảo vệ file khỏi truy cập trái phép và đặt retention policy.
- Đã có phương án dump trước khi process restart hoặc bị terminate.

## 19. Những điểm cần ghi nhớ

- JFR recording là tập event được thu thập theo settings; chọn event theo câu hỏi điều tra.
- Default phù hợp quan sát nền; profile/custom phù hợp điều tra sâu và cần đo overhead.
- Enabled bật/tắt event; threshold lọc event theo duration; period điều khiển sampling; stackTrace ghi call stack và làm tăng chi phí.
- Threshold không thay thế period. Threshold quá cao có thể loại bỏ nhiều hoạt động nhỏ nhưng tích lũy thành latency đáng kể.
- Duration giới hạn thời gian recording chạy; maxage và maxsize giới hạn dữ liệu được giữ trong recording disk-backed theo runtime.
- Disk recording phù hợp rolling history dài hạn; memory recording phù hợp cửa sổ ngắn nhưng vẫn tiêu thụ memory và cần dump kịp.
- Continuous recording với default settings và retention có giới hạn giúp lưu lịch sử trước incident.
- jcmd JFR.check/start/dump/stop quản lý recording; jfr summary/print/metadata xác minh và phân tích file.
- maxsize không phải quota filesystem; tính cả repository, dump, logs, bản copy và dung lượng cho tiến trình khác.
- JFR không bảo đảm zero overhead; đo CPU, latency, file growth và event volume trước khi triển khai rộng.
- dumponexit không bảo vệ mọi trường hợp kill/crash đột ngột; incident quan trọng nên dump chủ động.
- Recording có thể chứa stack trace, endpoint, path và custom data; bảo vệ như artifact chẩn đoán nhạy cảm.
