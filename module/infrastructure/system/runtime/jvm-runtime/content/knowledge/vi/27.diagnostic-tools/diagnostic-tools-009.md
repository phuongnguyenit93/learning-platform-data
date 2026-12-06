# Đánh giá chi phí tạm dừng, dung lượng tệp và ảnh hưởng khi lấy dữ liệu

## Mục tiêu bài học

Các công cụ chẩn đoán JVM cung cấp bằng chứng quan trọng khi điều tra latency, deadlock, memory leak, GC pressure hoặc native crash. Tuy nhiên, việc lấy dữ liệu cũng tiêu tốn tài nguyên. Một heap dump có thể tạo tệp rất lớn và gây áp lực I/O; thread dump có thể phải thu thập stack của hàng nghìn thread; JFR có thể tăng CPU, allocation và dung lượng recording tùy event settings; GC logging tạo dữ liệu liên tục; NMT có overhead trong runtime; core dump có thể cần nhiều dung lượng và thời gian ghi.

Không phải mọi thao tác chẩn đoán đều dừng toàn bộ JVM, và không phải mọi lần capture đều có cùng chi phí. Mức ảnh hưởng phụ thuộc công cụ, JDK, collector, kích thước heap, số thread, event settings, filesystem, storage throughput và tải hiện tại. Vì vậy, trước khi chạy một lệnh diagnostic, cần biết nó thu thập gì, có thể phối hợp với JVM như thế nào, tạo artifact lớn đến đâu, ghi vào đâu và làm tăng rủi ro nào.

Bài học này giúp bạn đánh giá chi phí trước khi thu thập dữ liệu, chọn artifact phù hợp với câu hỏi điều tra và thiết kế một quy trình capture an toàn. Mục tiêu là thu đủ bằng chứng để chẩn đoán mà vẫn giữ được khả năng phục vụ của ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt pause/safepoint, CPU overhead, allocation, memory pressure và I/O cost.
- Đánh giá chi phí của thread dump, heap dump, JFR, GC log, NMT và core dump.
- Ước lượng dung lượng artifact và tốc độ ghi cần thiết.
- Nhận biết yếu tố làm tăng kích thước dump hoặc thời gian capture.
- Chọn mức chi tiết và thời lượng recording phù hợp.
- Lập kế hoạch capture theo mức độ sự cố và ngân sách tài nguyên.
- Bảo vệ dữ liệu nhạy cảm trong diagnostic artifacts.
- Xác minh artifact đã ghi hoàn chỉnh và có thể phân tích.
- Đo overhead của hoạt động chẩn đoán và xác định điều kiện dừng/rollback.

## 1. Chi phí chẩn đoán gồm những gì?

Một thao tác diagnostic có thể tác động đến nhiều lớp của hệ thống. Không nên chỉ hỏi “lệnh này có gây pause không?” mà cần xem tổng chi phí.

### 1.1. Pause và phối hợp với JVM

Một số thao tác cần JVM phối hợp tại safepoint hoặc cần đồng bộ trạng thái thread/object. Trong khoảng phối hợp đó, một số hoặc toàn bộ Java threads có thể tạm dừng tùy operation và implementation.

Cần phân biệt:

- **Stop-the-world pause:** application threads dừng trong một khoảng thời gian.
- **Safepoint coordination:** JVM đưa các Java threads tới trạng thái an toàn để thực hiện một operation; thời gian đạt safepoint và thời gian operation là hai phần khác nhau.
- **Concurrent work:** công cụ thu thập dữ liệu trong khi application tiếp tục chạy, nhưng vẫn tiêu thụ CPU, memory và I/O.
- **Asynchronous recording:** dữ liệu được ghi theo event trong quá trình chạy, nhưng event production và buffer management vẫn có overhead.

Không suy ra rằng mọi lệnh jcmd, mọi MXBean call hoặc mọi JFR recording đều gây full stop-the-world. Kiểm tra command impact và tài liệu của đúng JDK.

### 1.2. CPU overhead

CPU có thể được dùng cho:

- Duyệt object graph hoặc thread list.
- Thu thập stack trace và monitor information.
- Serialize MBean/JFR data.
- Chuyển dữ liệu thành HPROF hoặc format khác.
- Nén artifact nếu có.
- Ghi dữ liệu, checksum và metadata.
- Chạy profiler hoặc event processing.

Khi CPU quota của container đã gần cạn, thêm diagnostic work có thể làm request latency tăng và kéo dài thời gian hoàn thành workload.

### 1.3. Memory overhead

Diagnostic operation có thể dùng:

- Buffer tạm trong JVM.
- Native buffers và recording buffers.
- Object tạm cho ThreadInfo, CompositeData hoặc metrics.
- Memory cho compression hoặc serialization.
- File cache của OS khi ghi artifact.
- Heap hoặc native memory bổ sung cho agent/profiler.

Một công cụ có thể không tạo heap dump lớn nhưng vẫn làm RSS tăng do native buffer hoặc page cache. Cần theo dõi cả heap và process/container memory.

### 1.4. I/O và storage

Ghi artifact lớn có thể:

- Tạo disk throughput cao.
- Làm filesystem latency tăng.
- Cạnh tranh I/O với database log, application log hoặc dữ liệu production.
- Làm đầy volume hoặc ephemeral storage.
- Gây lỗi ghi giữa chừng nếu quota hết.
- Làm chậm process khi output được ghi đồng bộ hoặc buffer bị flush.

Dung lượng còn trống phải đủ cho artifact, temporary files và các file đang được tạo bởi process khác.

### 1.5. Network và serialization

Remote JMX, remote profiler hoặc upload artifact có thể thêm network cost. Một heap dump nhiều GiB gửi qua network có thể làm nghẽn đường truyền hoặc kéo dài thời gian điều tra. Ưu tiên thu tại host/container, xác minh artifact rồi truyền theo kênh có kiểm soát.

### 1.6. Chi phí vận hành và bảo mật

Diagnostic artifact có thể chứa:

- Nội dung object trong heap.
- Access token, session ID, password hoặc API key còn trong memory.
- SQL, query parameters và dữ liệu cá nhân.
- URL, endpoint nội bộ và topology.
- Thread names, class names và đường dẫn file.
- Dữ liệu native hoặc request payload.

Artifact cần quyền truy cập, encryption, retention và quy trình xóa phù hợp. Heap dump không nên được xem như log vô hại.

## 2. Phân biệt thời gian pause và thời gian capture

Một diagnostic command có thể mất 30 giây để hoàn thành nhưng chỉ một phần nhỏ trong thời gian đó là pause của application. Ngược lại, một operation ngắn vẫn có thể gây pause đáng kể nếu cần phối hợp JVM.

Nên ghi riêng:

- Thời điểm gửi lệnh.
- Thời điểm JVM bắt đầu xử lý nếu có thể quan sát.
- Thời gian đạt safepoint hoặc pause nếu công cụ expose.
- Thời gian thu thập dữ liệu.
- Thời gian ghi artifact.
- Thời điểm lệnh kết thúc.
- Thời điểm artifact được xác minh.

~~~text
Command timeline (minh họa)

request
  |
  v
+-----------+----------------------+----------------------+
| command   | JVM coordination     | collect/write        |
| dispatch  | safepoint or pause   | CPU + memory + I/O   |
+-----------+----------------------+----------------------+
  |                                                         |
  +---------------------- total duration ------------------+
~~~

Không phải mọi công cụ đều expose các mốc này riêng. Nếu chỉ đo tổng thời gian, hãy ghi rõ đó là command duration, không gọi toàn bộ thời gian đó là stop-the-world pause.

## 3. Thread dump: chi phí và giới hạn

Thread dump ghi trạng thái thread, stack trace, lock và đôi khi monitor/synchronizer information.

### 3.1. Những yếu tố làm tăng chi phí

- Số lượng thread.
- Độ sâu stack.
- Số frame cần định dạng.
- Số monitor và synchronizer đang được theo dõi.
- Cách lấy dump: MXBean, jcmd, jstack hoặc công cụ khác.
- Cách ghi output và nơi lưu.
- Số lần dump được lấy trong một incident.

Một process có vài chục thread thường tạo output nhỏ. Một process có hàng nghìn hoặc hàng chục nghìn thread có thể tạo dump lớn hơn và cần nhiều CPU để thu thập/format.

### 3.2. Thread dump không phải lịch sử

Một dump là snapshot trạng thái. Nó không cho biết thread đã ở trạng thái đó bao lâu hoặc trước đó đã chạy qua những frame nào.

Để nhận diện deadlock hoặc thread bị kẹt, có thể lấy một số dump cách nhau vài giây và so sánh stack. Tuy nhiên, không lấy dump liên tục với tần suất cao; việc lặp lại có thể làm tăng CPU, allocation và log volume mà không thêm nhiều thông tin.

### 3.3. Monitor/synchronizer detail

Các tùy chọn như lock detail có thể giúp tìm owner/waiter, nhưng cũng làm tăng lượng dữ liệu cần thu thập và format. Chỉ bật mức detail cần thiết cho câu hỏi điều tra.

### 3.4. Ví dụ thu thập có giới hạn

~~~bash
jcmd <pid> Thread.print
~~~

Nếu cần monitor/synchronizer detail và JDK hỗ trợ:

~~~bash
jcmd <pid> Thread.print -l
~~~

Lấy một hoặc vài dump có timestamp rõ ràng. Ghi lại PID, process start time, JDK version và workload state để không nhầm dump từ hai process khác nhau.

### 3.5. Khi nào thread dump phù hợp?

Dùng thread dump khi nghi ngờ deadlock hoặc lock contention, thread pool cạn worker, request bị block, executor không tiến triển, thread count tăng bất thường hoặc shutdown không hoàn tất.

Nếu cần biết thread tiêu thụ CPU theo thời gian, kết hợp CPU time hoặc JFR. Một thread ở trạng thái RUNNABLE trong dump không tự chứng minh nó đang dùng CPU liên tục.

## 4. Heap dump: dung lượng và tác động

Heap dump lưu object graph Java heap tại một thời điểm theo chế độ dump được chọn. Đây thường là artifact lớn nhất trong các công cụ chẩn đoán JVM thông dụng.

### 4.1. Dung lượng phụ thuộc yếu tố nào?

- Số lượng object và tổng dung lượng object được dump.
- Chế độ chỉ dump live objects hay bao gồm cả unreachable objects.
- Cấu trúc object graph và overhead format.
- Metadata và thông tin class.
- Tool/JDK implementation.
- Compression ở tầng lưu trữ hoặc sau capture.

Không lấy Xmx làm kích thước heap dump chính xác. Heap dump có thể nhỏ hơn hoặc khác đáng kể so với committed heap, nhưng nên dự trù dung lượng theo live/used heap và dữ liệu thực tế. Trong production, hãy chuẩn bị dung lượng dự phòng lớn hơn ước lượng ban đầu.

### 4.2. Heap dump có thể gây pause

Việc duyệt heap và tạo consistent object graph có thể cần JVM coordination và có thể tác động mạnh đến latency. Một số chế độ dump chỉ lấy live objects có thể yêu cầu collection trước khi dump; hành vi cụ thể phụ thuộc command, option và JDK.

Không giả định mọi heap dump đều gây đúng một full GC hoặc một pause cố định. Đọc command documentation của đúng runtime, thử nghiệm trên staging và quan sát GC/safepoint logs.

### 4.3. I/O có thể kéo dài sự cố

Ghi một file nhiều GiB lên volume chậm có thể mất nhiều thời gian. Nếu volume dùng chung với application logs hoặc database files, diagnostic capture có thể cạnh tranh I/O với workload chính.

Trước khi dump:

- Kiểm tra free space.
- Kiểm tra volume throughput/latency.
- Chọn filesystem có đủ quota.
- Tránh ghi vào volume đang gần đầy.
- Xác định đường dẫn và quyền file.
- Chuẩn bị cách dừng hoặc xử lý khi capture thất bại theo command contract.

### 4.4. Ví dụ jcmd

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
~~~

Một số JDK cung cấp option -all để bao gồm cả unreachable objects. Cú pháp và semantics cần được xác minh bằng:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Không chạy command theo một ví dụ trên Internet nếu chưa xác nhận option của JDK đang dùng.

### 4.5. Heap dump có dữ liệu nhạy cảm

Heap dump có thể chứa object đang giữ token, password, session, dữ liệu cá nhân hoặc nội dung request. Bảo vệ file như dữ liệu production nhạy cảm:

- Chỉ người được phép mới được truy cập.
- Ghi vào volume có encryption/access control.
- Không gửi qua chat hoặc ticket công khai.
- Dùng kênh transfer được phê duyệt.
- Đặt retention ngắn và xóa an toàn khi hết mục đích.
- Không tạo dump trên môi trường có dữ liệu thật nếu chưa có quyền và kế hoạch xử lý.

### 4.6. Khi nào heap dump phù hợp?

Dùng khi cần tìm object retention và GC roots, phân tích dominator tree, xác định collection/cache giữ object, so sánh retained heap giữa hai thời điểm hoặc kiểm tra wrapper Java giữ native resource.

Không dùng heap dump làm metric định kỳ hoặc polling mỗi vài giây.

## 5. Java Flight Recorder: chi phí theo profile và thời lượng

JFR ghi nhận event trong JVM theo thời gian. So với heap dump, JFR thường phù hợp hơn cho timeline và profiling kéo dài, nhưng chi phí phụ thuộc event settings và recording duration.

### 5.1. Những yếu tố ảnh hưởng overhead

- Event nào được bật.
- Event threshold và stack trace settings.
- Sampling frequency.
- Số thread và event rate.
- Recording duration.
- Buffer size và retention mode.
- Disk destination và dump/rotation policy.
- JDK version và implementation.

Profile mặc định như default hoặc profile có mục tiêu khác nhau. Không nên bật mọi event, stack trace và threshold thấp nhất trong production mà không đo.

### 5.2. In-memory và disk recording

Recording có thể dùng buffer trong memory hoặc ghi ra file. In-memory recording có giới hạn dữ liệu giữ lại; sự kiện cũ có thể bị ghi đè theo cấu hình. Disk recording giữ dữ liệu lâu hơn nhưng cần dung lượng và I/O.

Khi cần điều tra một incident ngắn, có thể bắt đầu recording theo thời hạn. Với recording dài, cần rotation, retention và kiểm tra file growth.

### 5.3. Ví dụ bắt đầu recording có thời hạn

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=120s filename=/secure-diagnostics/incident.jfr
~~~

Cú pháp và khả năng ghi file phụ thuộc JDK. Xem:

~~~bash
jcmd <pid> help JFR.start
~~~

Sau khi hoàn tất, kiểm tra:

~~~bash
jfr summary /secure-diagnostics/incident.jfr
jfr metadata /secure-diagnostics/incident.jfr
~~~

JFR có thể ghi event về GC, allocation, thread, lock, CPU và I/O tùy profile. Event availability thay đổi theo JDK. Không giả định mọi native library call hoặc application-level resource close đều được ghi tự động.

### 5.4. Dung lượng JFR

Dung lượng phụ thuộc event rate, stack trace, duration và settings. Một recording ngắn với profile nhẹ có thể nhỏ; recording dài và event dày có thể tạo file lớn nhanh.

Ước lượng sơ bộ từ một lần chạy đại diện:

~~~text
estimated_size =
    observed_bytes_per_second * planned_duration_seconds
    + safety_margin
~~~

Đây chỉ là dự báo; event rate trong incident có thể cao hơn bình thường. Theo dõi file growth và đặt giới hạn storage.

### 5.5. JFR không thay thế heap dump

JFR hữu ích cho timeline, allocation sampling và runtime events. Heap dump hữu ích cho object graph và retained references tại một thời điểm. Chọn theo câu hỏi điều tra; đôi khi cần cả hai nhưng không nhất thiết thu đồng thời.

## 6. GC logs: chi phí thấp hơn nhưng liên tục

GC logging giúp đọc pause, phase, heap occupancy, concurrent work và ergonomic decisions. Logging thường có chi phí thấp hơn heap dump, nhưng chạy liên tục và tạo volume theo tần suất GC cùng mức verbosity.

### 6.1. Unified logging

Trên JDK 9+:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Có thể điều chỉnh tag và level theo câu hỏi. Ví dụ chỉ cần GC summary thì không nhất thiết bật mọi tag ở debug/trace.

### 6.2. Legacy logging

JDK 8 dùng nhóm option legacy như:

~~~bash
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log
~~~

Không trộn cú pháp unified logging của JDK 9+ với JDK 8.

### 6.3. File rotation và retention

Dùng file rotation hoặc log collector để tránh một file tăng vô hạn. Xác định kích thước tối đa mỗi file, số file giữ lại, tổng disk budget, cách thu log khi process restart, quyền truy cập và hành vi khi filesystem đầy.

### 6.4. Verbosity và I/O

Tăng log level làm tăng số event và text output. Nếu GC xảy ra thường xuyên, log có thể tăng nhanh. Ghi ra volume chậm hoặc đồng bộ có thể làm tăng I/O contention.

Không tắt GC logs chỉ vì file lớn; hãy giảm verbosity, rotate và giữ các trường cần thiết để điều tra.

## 7. Native Memory Tracking và OS diagnostics

### 7.1. Native Memory Tracking

NMT theo dõi một số nhóm native memory của HotSpot. Bật NMT khi JVM khởi động, ví dụ:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể dùng:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT có runtime overhead và không theo dõi đầy đủ mọi allocation của thư viện native bên thứ ba. Mức detail có thể tốn chi phí hơn summary. Chỉ bật level cần thiết và đo overhead trên workload đại diện.

### 7.2. OS metrics

OS metrics như RSS, PSS, file descriptors, handles, socket state, CPU và I/O thường rẻ hơn full dump. Chúng cũng có giới hạn semantics:

- RSS không bằng Java heap used.
- File descriptor count không cho biết resource owner.
- TCP TIME_WAIT không đồng nghĩa socket object còn mở trong Java.
- Container memory accounting có thể bao gồm page cache và memory ngoài heap.
- Handle count trên Windows gồm nhiều loại kernel object.

Dùng OS metrics làm tín hiệu đầu tiên, sau đó thu diagnostic artifact khi có giả thuyết cụ thể.

### 7.3. Core dump

Core dump có thể chứa phần lớn memory image của process cùng register/thread state tùy OS và cấu hình. Nó có thể rất lớn và tạo I/O nặng. Core thường được tạo sau crash hoặc theo cơ chế dump của OS; không coi nó như một snapshot nhẹ để polling.

Trước khi bật core dump:

- Kiểm tra ulimit/core pattern hoặc cấu hình Windows dump.
- Xác định dung lượng và filesystem.
- Xác định nơi lưu và quyền truy cập.
- Kiểm tra cơ chế upload/retention.
- Đánh giá nguy cơ lộ dữ liệu nhạy cảm.
- Thử quy trình trên staging.

Core dump đặc biệt hữu ích cho native crash, memory corruption và JVM crash mà log Java không giải thích được.

## 8. So sánh chi phí giữa các artifact

| Artifact | Nội dung chính | Pause/coordination | Kích thước thường gặp | Tần suất phù hợp |
|---|---|---|---|---|
| Thread dump | Thread state, stack, locks | Có thể cần JVM coordination; tùy cách lấy | Nhỏ đến lớn theo thread/stack count | Theo trigger, vài snapshot có khoảng cách |
| Heap dump | Java object graph | Có thể gây pause/GC tùy mode/JDK | Lớn, có thể nhiều GiB | Sự cố memory, hiếm |
| JFR | Runtime events theo thời gian | Thường ghi concurrent; overhead tùy settings | Tăng theo event rate/duration | Có thể liên tục với profile phù hợp hoặc theo trigger |
| GC log | GC events và phase | Logging không phải heap dump; chi phí CPU/I/O | Tăng theo GC rate/verbosity | Thường bật có rotation |
| NMT summary | HotSpot native memory categories | Không phải dump toàn process; có runtime overhead | Output nhỏ | Poll theo chu kỳ chậm |
| NMT detail/diff | Chi tiết allocation category/call site tùy mode | Overhead cao hơn summary | Output lớn hơn | Theo điều tra |
| Core dump | Process memory/thread state | Thường gắn với crash/dump operation | Rất lớn, có thể gần memory image process | Chỉ khi cần điều tra crash/native failure |

Bảng chỉ mang tính định hướng. Pause và kích thước thực tế phụ thuộc JDK, OS, process, option và storage. Luôn xác minh command impact trên runtime cụ thể.

## 9. Ước lượng dung lượng và thời gian ghi

### 9.1. Công thức ngân sách dung lượng

~~~text
required_free_space >=
    heap_dump_estimate
  + core_dump_estimate
  + jfr_estimate
  + log_growth_during_capture
  + temporary_files
  + safety_margin
~~~

Không cộng các estimate quá lạc quan. Nếu có thể, chỉ tạo một artifact lớn tại một thời điểm. Giữ headroom cho application logs và dữ liệu hệ thống.

### 9.2. Ước lượng thời gian ghi

~~~text
write_time_seconds =
    artifact_size_bytes / effective_write_bytes_per_second
~~~

Effective write throughput thường thấp hơn tốc độ quảng cáo của disk do filesystem, encryption, compression, network mount, contention và cache. Dùng số đo thực tế từ cùng volume.

Ví dụ minh họa: artifact 8 GiB ghi hiệu dụng 200 MiB/s cần tối thiểu khoảng 41 giây chỉ cho phần ghi tuyến tính. Thời gian capture thực tế còn có bước chuẩn bị, serialization và flush.

### 9.3. Nhiều capture đồng thời

Nếu ba process cùng ghi heap dump lớn vào một volume, tổng throughput bị chia sẻ và I/O contention có thể tăng mạnh. Một capture có thể làm chậm các capture khác và workload production.

Dùng concurrency limit. Trong nhiều trường hợp, tuần tự capture có kiểm soát an toàn hơn tạo đồng thời.

### 9.4. File size không dự đoán trực tiếp pause

Artifact lớn có thể chủ yếu làm tăng thời gian ghi sau khi dữ liệu đã được thu thập; artifact nhỏ vẫn có thể cần coordination đáng kể. Không dùng file size làm đại diện duy nhất cho pause.

## 10. Quy trình chọn công cụ theo câu hỏi

| Câu hỏi | Bằng chứng nên bắt đầu | Bằng chứng sâu hơn |
|---|---|---|
| Thread nào bị block? | Thread count, một thread dump | Nhiều dump, lock details, JFR |
| Heap object nào bị giữ? | Heap trend sau GC, allocation profile | Heap dump và dominator tree |
| GC pause đến từ phase nào? | GC log summary | Unified logging chi tiết, JFR |
| Native memory tăng ở đâu? | RSS, NMT summary, buffer pool | NMT detail, native profiler, library metrics |
| CPU bị tiêu thụ bởi ai? | Process CPU, thread CPU sample | JFR, profiler, OS perf tools |
| JVM crash trong native code? | hs_err log, OS event | Core dump, native debugger |
| Request latency tăng lúc nào? | Latency histogram, GC/safepoint timeline | JFR, distributed trace |

Bắt đầu từ bằng chứng ít tốn kém và tăng mức chi tiết khi câu hỏi vẫn chưa được trả lời.

## 11. Quy trình capture an toàn trong production

### Bước 1: Xác định câu hỏi

Viết một câu hỏi điều tra cụ thể, ví dụ “thread nào giữ lock của pool?” hoặc “object nào giữ 5 GiB retained heap?”. Không thu mọi artifact chỉ vì đang có incident.

### Bước 2: Xác định process chính xác

Ghi PID, process start time, host/container identity, JDK vendor/version, JVM command line, collector, heap limit, current load và incident timestamp.

PID có thể được tái sử dụng. Luôn xác minh process identity trước khi chạy command.

### Bước 3: Lấy baseline rẻ

Thu request latency/error rate, heap/GC counters, thread count, RSS/container memory, CPU quota/throttling, disk free space và I/O latency, pool active/idle/pending. Ghi timestamp và sample age.

### Bước 4: Đánh giá impact và dung lượng

Tra command help/documentation của đúng JDK. Ước lượng file size, duration và pause risk. Kiểm tra volume, quota, retention, permission và data sensitivity.

### Bước 5: Chọn capture nhỏ nhất đủ trả lời câu hỏi

Ví dụ:

- Thread contention: lấy vài thread dumps cách nhau vài giây.
- GC latency: bật/đọc GC logs và JFR phù hợp.
- Heap retention: lên lịch một heap dump sau khi xác nhận storage.
- Native crash: giữ hs_err/core dump workflow.
- Native memory growth: bắt đầu bằng NMT summary và OS metrics.

### Bước 6: Thu một artifact lớn tại một thời điểm

Giới hạn concurrent captures. Theo dõi application latency, CPU, memory, disk I/O và free space trong lúc capture.

### Bước 7: Xác minh artifact

Kiểm tra command exit status, file tồn tại và kích thước hợp lý, file không bị cắt hoặc còn đang ghi, tool có thể đọc summary/metadata, timestamp khớp incident, checksum nếu cần xác minh transfer, artifact được lưu đúng nơi và có access control.

### Bước 8: Dừng hoặc giảm capture khi có dấu hiệu xấu

Dừng capture mới nếu disk free space xuống dưới ngưỡng an toàn, application latency/error rate vượt mức cho phép, CPU throttling hoặc I/O saturation tăng mạnh, process memory tăng nguy hiểm, diagnostic command không tiến triển hoặc artifact không còn trả lời câu hỏi điều tra.

Chỉ dừng một operation đang chạy nếu command và runtime hỗ trợ cách hủy an toàn. Không kill process chỉ để xóa một artifact đang ghi trừ khi đã đánh giá hậu quả.

### Bước 9: Bảo vệ và bàn giao

Ghi ai thu thập, thời điểm, command/options, process identity, nơi lưu, kích thước và retention deadline. Chỉ chia sẻ với người có quyền cần thiết.

## 12. Ví dụ: quyết định capture khi p99 latency tăng

Giả sử API p99 tăng từ 80 ms lên 700 ms trong giờ cao điểm.

Không bắt đầu bằng heap dump chỉ vì latency tăng. Thực hiện theo thứ tự:

1. Kiểm tra request latency, throughput và error rate.
2. Đối chiếu GC logs và safepoint logs trong cùng khoảng thời gian.
3. Xem thread count, CPU throttling và pool queue.
4. Nếu nghi lock contention, lấy một vài thread dump có khoảng cách.
5. Nếu nghi CPU hoặc scheduling, dùng JFR profile có thời hạn.
6. Chỉ lấy heap dump nếu có bằng chứng heap retention/allocation pressure cần object graph.
7. Đánh giá capture impact và volume trước khi dump.
8. Sau capture, xác minh artifact và so sánh latency trong lúc capture với baseline.

Cách này giảm nguy cơ tạo thêm một pause lớn khi sự cố hiện tại vốn đã là latency.

## 13. Ví dụ: điều tra memory growth

Giả sử RSS tăng từ 3 GiB lên 7 GiB nhưng heap used sau GC ổn định.

1. Xem container memory, RSS/PSS và NMT summary.
2. Xem BufferPoolMXBean và direct memory metrics.
3. Kiểm tra thread count và native stack.
4. Kiểm tra native library/allocator metrics.
5. Nếu NMT summary cho thấy category tăng, lấy baseline/diff.
6. Nếu heap có retained object tăng, lên kế hoạch heap dump.
7. Nếu native crash hoặc corruption nghi ngờ, cân nhắc core dump.
8. Đánh giá storage và sensitivity trước khi tạo artifact lớn.

Heap dump có thể không giải thích phần RSS tăng ngoài Java heap. Chọn công cụ dựa trên memory category cần điều tra.

## 14. Ví dụ: ước lượng ngân sách capture

Giả sử staging có:

- Heap dump dự kiến 5 GiB.
- JFR recording 300 MiB.
- GC logs dự kiến 100 MiB trong cửa sổ capture.
- Temporary/transfer overhead 500 MiB.
- Safety margin 30%.

Tổng dữ liệu thô là khoảng 5.9 GiB. Với margin 30%, nên dành khoảng 7.7 GiB hoặc hơn, tùy cách filesystem/transfer tạo temporary copy.

Nếu volume còn 6 GiB, không nên bắt đầu capture heap dump. Chọn volume khác hoặc thu bằng chứng nhẹ hơn trước.

Đây là ví dụ ngân sách; heap dump thực tế và temporary storage có thể khác. Hãy đo từ một lần capture đại diện trên cùng JDK và workload.

## 15. Bảo vệ dữ liệu và retention

### 15.1. Phân loại artifact

- Thread dump: có thể chứa tên thread, class, URL, query hoặc thông tin nội bộ.
- Heap dump: có thể chứa dữ liệu ứng dụng và secret trong object.
- JFR: có thể chứa stack, class, method, file path, socket/I/O metadata và application events.
- GC log: thường ít dữ liệu ứng dụng hơn nhưng vẫn có path, host hoặc runtime metadata.
- Core dump: có thể chứa toàn bộ memory image, bao gồm secret và dữ liệu người dùng.

### 15.2. Quy tắc lưu trữ

- Dùng thư mục/volume dành riêng cho diagnostics.
- Giới hạn quyền đọc/ghi.
- Mã hóa khi lưu và khi truyền nếu policy yêu cầu.
- Không ghi artifact nhạy cảm vào public bucket hoặc ticket đính kèm mở.
- Ghi owner và mục đích điều tra.
- Đặt retention deadline.
- Xóa theo quy trình an toàn sau khi hoàn tất.

### 15.3. Không chỉnh sửa artifact gốc

Nếu cần chia sẻ một phần, tạo bản trích xuất hoặc báo cáo riêng theo quy trình bảo mật. Giữ artifact gốc bất biến để bảo toàn bằng chứng và checksum.

## 16. Đo overhead của diagnostic operation

### 16.1. So sánh trước, trong và sau capture

| Giai đoạn | Metric cần theo dõi |
|---|---|
| Trước capture | p99, throughput, CPU, RSS, disk I/O, GC |
| Trong capture | Các metric trên, command duration, file growth, free space |
| Sau capture | Thời gian phục hồi, GC behavior, artifact integrity |

### 16.2. A/B trên staging

Chạy cùng workload hai lần:

- A: không chạy diagnostic operation.
- B: chạy operation với đúng options và destination dự kiến.

So sánh p95/p99, throughput, CPU, allocation, GC pause, RSS và disk latency. Lặp lại để giảm noise.

### 16.3. Không benchmark trên production lần đầu

Thử command, options, output format, storage path và cách phân tích trên staging hoặc canary. Production capture chỉ nên diễn ra sau khi biết rủi ro và có ngưỡng dừng.

### 16.4. Ghi kết quả thực tế

Với mỗi command, lưu JDK vendor/version, command và options, heap size, thread count và workload, artifact size, capture duration, pause/safepoint observations nếu có, CPU/RSS/disk I/O delta, application latency impact và kết quả integrity check.

Dữ liệu này tạo bảng tham chiếu cho lần điều tra sau.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Command chạy 30 giây nghĩa là JVM pause 30 giây | Tổng command duration có thể gồm capture và I/O |
| Mọi diagnostic command đều gây full GC | Tác động phụ thuộc command, mode, JDK |
| Heap dump luôn bằng Xmx | Kích thước phụ thuộc object được dump và format |
| Thread dump luôn nhỏ | Nhiều thread/stack/lock detail có thể tạo output lớn |
| JFR luôn miễn phí | Event settings, sampling và duration tạo overhead |
| GC logging không tốn tài nguyên | Logging tạo CPU, I/O và disk growth |
| NMT theo dõi mọi native allocation | NMT chỉ bao phủ các nhóm được HotSpot theo dõi |
| Core dump chỉ chứa stack trace | Có thể chứa phần lớn process memory image |
| Có đủ disk là có thể dump | Cần throughput, latency, quota, permission và retention |
| Một heap dump là cách tốt nhất cho mọi memory issue | Native memory và CPU issue cần bằng chứng khác |
| Có thể chạy nhiều dump đồng thời để tiết kiệm thời gian | Cạnh tranh CPU/I/O có thể làm cả hệ thống chậm hơn |
| Artifact có thể chia sẻ tự do | Dump có thể chứa secret và dữ liệu người dùng |
| Tăng verbosity luôn giúp điều tra | Chi tiết thừa làm tăng overhead và noise |

## 18. Checklist trước khi thu diagnostic data

- Câu hỏi điều tra đã được viết rõ chưa?
- Process identity và JDK version đã được xác minh chưa?
- Đã xác định command/option đúng cho JDK hiện tại chưa?
- Operation có thể gây safepoint/pause không?
- Thời gian capture và thời gian ghi đã được tách biệt chưa?
- Đã ước lượng artifact size và disk throughput chưa?
- Free space có đủ cho artifact, temporary files và safety margin không?
- Volume có đang dùng chung với application/database logs không?
- CPU, memory, I/O và latency có ngưỡng theo dõi không?
- Có giới hạn số capture đồng thời không?
- Có điều kiện dừng khi hệ thống xấu đi không?
- Artifact có thể chứa secret hoặc dữ liệu cá nhân không?
- Destination có access control và encryption phù hợp không?
- Có retention deadline và quy trình xóa không?
- Có xác minh file hoàn chỉnh và có thể đọc sau capture không?
- Có ghi command, timestamp, size và overhead thực tế không?

## Ghi nhớ

Mỗi diagnostic artifact có một cấu trúc chi phí khác nhau. Thread dump phụ thuộc số thread và stack; heap dump có thể cần JVM coordination, tạo file lớn và tác động latency; JFR phụ thuộc event settings, sampling và duration; GC logs tạo CPU/I/O và disk growth liên tục; NMT có runtime overhead; core dump có thể rất lớn và chứa gần như toàn bộ memory image của process. Tổng command duration không đồng nghĩa với stop-the-world pause, và file size không dự đoán trực tiếp pause. Hãy bắt đầu từ metric rẻ, chọn artifact nhỏ nhất đủ trả lời câu hỏi, ước lượng storage và I/O, giới hạn capture đồng thời, theo dõi latency/CPU/memory/disk trong lúc thu, rồi xác minh artifact và bảo vệ dữ liệu nhạy cảm. Đo overhead trên staging trước khi đưa quy trình vào production và lưu kết quả để lần điều tra sau có thể ra quyết định dựa trên bằng chứng.

