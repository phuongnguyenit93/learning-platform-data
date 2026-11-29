# Thu thập đủ bằng chứng và tránh lộ bí mật trong bản ghi

JFR recording, thread dump, heap dump và log giúp xác định lỗi JVM, nhưng chúng cũng có thể chứa thông tin nội bộ hoặc dữ liệu nhạy cảm. Một file JFR có thể lưu command-line arguments, system properties, environment variables, stack traces và event do ứng dụng tự tạo. Thread dump có thể để lộ tên thread, tên lớp, đường dẫn source và lock. Heap dump có thể chứa object graph cùng chuỗi, byte array, session, token hoặc payload đang nằm trong heap. Diagnostic command như `VM.command_line` và `VM.system_properties` có thể in trực tiếp cấu hình khởi chạy.

Vì vậy, **bản ghi chẩn đoán phải được quản lý như một tập dữ liệu có thể chứa bí mật**, kể cả khi mục đích ban đầu chỉ là tìm lỗi hiệu năng. JDK 27 bổ sung JFR In-Process Data Redaction (JEP 536), giúp che một số command-line arguments, giá trị system property và environment variable ngay trong JVM. Cơ chế này là lớp bảo vệ hữu ích, nhưng phạm vi có giới hạn; nó không làm sạch heap dump, thread dump, application log hoặc mọi event trong JFR.

## 1. Xác định dữ liệu nào có thể xuất hiện trong bằng chứng

Không có loại artifact nào mặc định hoàn toàn an toàn. Mức rủi ro phụ thuộc event được bật, cách ứng dụng ghi log, dữ liệu đang sống trong heap và các trường do nhóm phát triển tự định nghĩa.

| Artifact | Thông tin có thể xuất hiện | Rủi ro cần xem xét |
|---|---|---|
| JFR recording | Command-line arguments, system properties, environment variables, JVM flags, thread names, stack traces, I/O metadata, custom event fields | Token trong `-D` hoặc biến môi trường, tên tenant, đường dẫn nội bộ, hostname, dữ liệu do custom event ghi |
| Thread dump | Tên thread, thread ID, trạng thái, stack frames, lock và owner information | Thread name có thể chứa request ID, email hoặc tenant; stack có thể để lộ tên package, class, method và đường dẫn |
| Heap dump (HPROF) | Object graph, instance, `String`, primitive array, object field và dữ liệu của virtual thread | Credential, cookie, access token, private key dạng object/byte array, thông tin cá nhân, request payload, cache và dữ liệu phiên |
| GC log | Collector, GC cause, heap occupancy, pause, safepoint, worker và thời gian | Có thể tiết lộ cấu hình, tải, kích thước heap, nhịp hoạt động và chi tiết triển khai; log mở rộng có thể chứa thêm metadata |
| Application log | Message, exception, URL, header, SQL, request/response, correlation ID và payload tùy cách log | Có thể chứa gần như mọi loại bí mật nếu ứng dụng ghi dữ liệu thô |
| Diagnostic command output | Command line, system properties, VM flags, class names, thread/lock information, heap histogram | Một số lệnh in trực tiếp giá trị cấu hình hoặc dữ liệu heap; output có thể bị lưu trong terminal history hoặc CI log |

### JFR recording

JFR ghi các event có timestamp, duration, thread, stack trace và các trường dữ liệu được định nghĩa bởi JVM hoặc ứng dụng. Recording có thể chứa:

- `jdk.JVMInformation`, `jdk.InitialSystemProperty` và `jdk.InitialEnvironmentVariable`, gồm thông tin lúc JVM khởi chạy.
- Thread, monitor, file I/O, socket I/O, class loading, GC và các event runtime khác.
- Event do ứng dụng tự định nghĩa bằng JFR API. Trường custom event có thể chứa bất kỳ dữ liệu nào mà code ghi vào.

Không giả định JFR chỉ chứa số liệu hiệu năng. Ví dụ, một custom event ghi nguyên URL hoặc request label có thể đưa token, account ID hay dữ liệu khách hàng vào recording dù các event JVM đã được redaction.

### Thread dump

`jcmd <pid> Thread.print` in platform threads và mounted virtual threads với stack trace. `Thread.dump_to_file` có thể tạo dump văn bản hoặc JSON cho toàn bộ threads, gồm tên, trạng thái, timestamp và thông tin lock. Thread dump thông thường không phải heap dump và không liệt kê toàn bộ local variable; tuy vậy, tên thread, stack frame, lock và thông tin hệ thống vẫn có thể nhạy cảm. Nếu ứng dụng đưa user ID hoặc dữ liệu request vào thread name, dữ liệu đó sẽ xuất hiện trong dump.

### Heap dump

`jcmd <pid> GC.heap_dump <file>` tạo HPROF dump của Java heap. Đây là loại artifact có độ nhạy cao nhất trong nhiều cuộc điều tra vì có thể giữ lại nội dung object đang sống: chuỗi, mảng byte, object cấu hình, session, cache, request và reference tới credential. Heap dump có thể chứa cả virtual threads trong heap. Lệnh có impact cao và mặc định yêu cầu Full GC, trừ khi dùng tùy chọn `-all`.

Chỉ thu heap dump khi câu hỏi điều tra thực sự cần object graph hoặc retained object. Đừng tạo heap dump chỉ vì muốn có thêm bằng chứng “phòng khi cần”; file thường lớn, tốn thời gian tạo và có thể chứa nhiều dữ liệu hơn mức cần thiết.

### GC log và application log

GC log chuẩn thường hữu ích để xem pause, heap occupancy, collector phase và safepoint; nó không phải nơi ghi payload request. Tuy nhiên, vẫn nên coi log là dữ liệu nội bộ vì nó mô tả cấu hình và hành vi vận hành. Application log có rủi ro lớn hơn: message, exception, SQL, URL query, header và payload phụ thuộc trực tiếp vào cách ứng dụng ghi log.

### Diagnostic command output

Một số lệnh `jcmd` in ra dữ liệu cần kiểm soát riêng:

| Lệnh | Nội dung | Cách phân loại |
|---|---|---|
| `jcmd <pid> VM.command_line` | Command line dùng để khởi chạy JVM | Nhạy cảm nếu có secret trong argument |
| `jcmd <pid> VM.system_properties` | Tất cả system properties | Nhạy cảm; có thể chứa password, token, URL hoặc đường dẫn |
| `jcmd <pid> VM.flags` | VM flags và giá trị hiện tại | Nội bộ; kiểm tra đường dẫn, cấu hình và giá trị tùy chỉnh |
| `jcmd <pid> Thread.print -l` | Stack của thread và lock information | Nội bộ; có thể để lộ thread name, package và lock |
| `jcmd <pid> GC.class_histogram` | Thống kê class và số lượng/size object | Ít nội dung hơn heap dump nhưng vẫn tiết lộ cấu trúc ứng dụng |
| `jcmd <pid> GC.heap_dump ...` | HPROF heap dump | Rất nhạy cảm, cần phê duyệt và lưu trữ hạn chế |

Ngay cả `jcmd -l` cũng hiển thị main class cùng command-line arguments của các JVM được liệt kê. Không đưa output đó vào ticket hoặc chat công khai nếu chưa kiểm tra.

## 2. JDK 27: JFR In-Process Data Redaction

JEP 536 được tích hợp trong JDK 27. JFR mặc định che một số command-line arguments và giá trị ban đầu của environment variables/system properties trước khi các giá trị đó được ghi ra recording. Giá trị bị che được thay bằng `[REDACTED]`. Không cần bật một cờ riêng để có các bộ lọc mặc định.

Có thể xem các bộ lọc mặc định và ví dụ cấu hình bằng:

~~~bash
java -XX:FlightRecorderOptions:help
~~~

JDK 27 cung cấp hai sub-option:

| Sub-option | Dữ liệu được chọn để che | Cách khớp |
|---|---|---|
| `redact-key` | Value của environment variable và system property có key khớp; gồm cả `-Dkey=value` trong event JVM information | Glob không phân biệt hoa/thường, hỗ trợ `*` và `?` |
| `redact-argument` | Command-line argument khớp với filter | Glob không phân biệt hoa/thường, hỗ trợ `*` và `?`; có thể mô tả nhiều argument bằng dấu cách |

Ví dụ, nếu ứng dụng có các key riêng như `internal-service-secret` và `tenant-api-key`, hãy bổ sung filter vào danh sách mặc định:

~~~bash
java "-XX:FlightRecorderOptions:redact-key=+*internal-service-secret*;*tenant-api-key*" \
     -XX:StartFlightRecording=filename=incident.jfr,settings=default \
     -jar service.jar
~~~

Ký tự `+` yêu cầu thêm filter vào bộ mặc định. Nếu bỏ `+`, danh sách tùy chỉnh thay thế bộ lọc mặc định; thao tác này có thể vô tình bỏ các pattern bảo vệ password/token có sẵn. Danh sách pattern phân cách bằng dấu chấm phẩy. Khi có khoảng trắng trong filter, phải quote toàn bộ JVM option để shell truyền thành một argument duy nhất.

Ví dụ bổ sung filter cho một cặp command-line arguments:

~~~bash
java "-XX:FlightRecorderOptions:redact-argument=+--access-token *" \
     -XX:StartFlightRecording=filename=incident.jfr,settings=default \
     -jar service.jar
~~~

Filter argument có khoảng trắng có thể khớp cả option và giá trị đứng sau nó. Với các argument chứa khoảng trắng hoặc được đóng gói theo định dạng riêng, việc khớp là best-effort; không coi filter glob là bộ phân tích cú pháp mọi định dạng command line.

Có thể lưu các pattern trong file, mỗi dòng một pattern, rồi tham chiếu bằng `@<filename>`. Điều này giúp quản lý danh sách dài, nhưng file filter cũng là cấu hình nhạy cảm và cần được version-control, review và bảo vệ như cấu hình JVM khác.

### Phạm vi redaction có giới hạn

Redaction của JDK 27 áp dụng cho các event cụ thể:

- `redact-argument` áp dụng cho command-line arguments trong `jdk.JVMInformation`, property `java.command` trong `jdk.InitialSystemProperty`, và phần command-line text khớp trong value của `jdk.InitialEnvironmentVariable`.
- `redact-key` áp dụng cho `jdk.InitialSystemProperty`, `jdk.InitialEnvironmentVariable` và `jdk.JVMInformation` với `-Dkey=...`.
- Các event khác như `jdk.ProcessStart` (process con) không được `redact-argument` che.
- `jdk.InitialSecurityProperty` không được `redact-key` che.
- Custom JFR event và các field tùy ý của ứng dụng không tự động được kiểm tra để tìm secret.

Các bộ lọc là heuristic dựa trên tên key hoặc nội dung argument, không phải hệ thống phát hiện bí mật theo ngữ nghĩa. Nếu credential được lưu dưới key như `cfg1`, `x`, `endpoint` hoặc trong một payload không có tên gợi ý, pattern mặc định có thể không nhận ra. Ngược lại, một key hợp lệ có chữ `password` trong tên có thể bị che dù value không phải bí mật.

**Không dùng `redact-key=none` hoặc `redact-argument=none` trong production** để “giữ nguyên dữ liệu”. Các giá trị `none` tắt bộ lọc tương ứng, làm mất lớp bảo vệ mặc định. Nếu cần điều tra một giá trị cụ thể, hãy tạo một bản ghi kiểm soát với dữ liệu thử nghiệm không chứa credential thật.

### Xác minh redaction bằng dữ liệu giả

Trước khi đưa filter tùy chỉnh vào production, chạy thử trên môi trường staging với giá trị giả, ví dụ:

~~~text
DEMO_API_TOKEN=not-a-real-secret
-Ddemo.password=not-a-real-password
--access-token not-a-real-token
~~~

Tạo một JFR recording, sau đó kiểm tra các event có liên quan trong vùng làm việc được bảo vệ:

~~~bash
jfr print --events jdk.JVMInformation,jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable test-redaction.jfr
~~~

Xác nhận các value thử nghiệm đã được thay bằng `[REDACTED]` ở đúng event. Lệnh `jfr print` có thể in dữ liệu chưa được che từ event khác; chỉ chạy trên máy hoặc workspace hạn chế truy cập và không chuyển output thô vào terminal log, CI log hay ticket. Việc kiểm tra này xác minh các filter đang thử, không chứng minh mọi secret trong ứng dụng đều được bảo vệ.

Redaction là thao tác trong JVM khi event được tạo. Không thể dùng cấu hình startup mới để làm sạch ngược một recording đã thu thập. Với recording cũ hoặc dữ liệu khác, cần quy trình xử lý artifact riêng.

## 3. Chọn mức thu thập theo câu hỏi điều tra

Thu thập càng nhiều dữ liệu thì chi phí, dung lượng và nguy cơ lộ thông tin càng cao. Bắt đầu bằng artifact ít xâm lấn nhất có thể trả lời câu hỏi.

| Câu hỏi | Thu thập ban đầu | Chỉ nâng mức khi |
|---|---|---|
| JVM có CPU/GC/lock spike không? | JFR `default.jfc` hoặc recording ngắn, GC log đã bật | Cần stack/event chi tiết hơn thì dùng recording `profile.jfc` ngắn |
| Thread nào đang block hoặc deadlock? | Một vài thread dump có timestamp | Cần xem lock hoặc virtual threads đầy đủ thì thêm `-l` hoặc JSON dump |
| Pool hoặc scheduler có backlog không? | Metric queue, active worker, rejected task, latency | Cần liên kết stack với task thì thêm JFR/thread dump |
| Heap tăng hoặc có leak không? | JFR memory/allocation events và class histogram | Cần object graph/GC roots thì cân nhắc heap dump hoặc JFR path-to-GC-roots |
| Cấu hình JVM khác môi trường dự kiến? | Version, VM flags đã lọc và config inventory | Chỉ dùng `VM.command_line` hoặc `VM.system_properties` trong vùng hạn chế khi thật sự cần |

JFR `default.jfc` phù hợp cho continuous recording với overhead thấp; `profile.jfc` thu thập nhiều dữ liệu hơn và có thể ảnh hưởng hiệu năng hơn. Một recording profile ngắn thường hợp lý hơn việc bật mọi event chi tiết trong thời gian dài.

Đối với heap dump, JDK 27 ghi nhận `GC.heap_dump` có impact cao, phụ thuộc kích thước và nội dung heap, và thường yêu cầu Full GC. Vì vậy, cần xác định câu hỏi cần trả lời, dung lượng đĩa, thời gian pause chấp nhận được và nơi lưu trước khi chạy.

## 4. Thu thập với quyền tối thiểu

### Chỉ người và tiến trình được ủy quyền mới thu thập

`jcmd` phải chạy trên cùng máy với JVM đích và dưới cùng effective user/group đã khởi chạy JVM. Dùng service account hoặc tài khoản vận hành được ủy quyền với quyền cần thiết cho đúng PID. Không chạy dưới quyền root/Administrator theo thói quen nếu không cần; không mở rộng quyền attach cho cả nhóm người dùng chỉ để thuận tiện.

Trước khi thu thập, xác định:

1. Incident/ticket và câu hỏi kỹ thuật cần trả lời.
2. Service, host hoặc workload bị ảnh hưởng; PID và JDK vendor/build.
3. Khoảng thời gian cần lấy, timezone và thời điểm sự cố.
4. Loại artifact tối thiểu cần thiết.
5. Người được phép thu thập, phân tích, xem và nhận artifact.
6. Thư mục staging đã được bảo vệ, dung lượng đủ và chính sách retention.

### Tạo thư mục staging hạn chế truy cập

Dùng một thư mục chuyên dụng nằm trên volume được mã hóa hoặc vùng lưu trữ được tổ chức phê duyệt. Cấp quyền chỉ cho service owner và nhóm incident response cần thiết; tránh thư mục tạm dùng chung, thư mục web server, workspace đồng bộ cloud hoặc thư mục build có quyền rộng.

Trên hệ thống Unix-like, có thể dùng quyền thư mục `0700` và file `0600` nếu phù hợp mô hình tài khoản. Trên Windows, dùng NTFS ACL để chỉ định rõ service account và nhóm được phép đọc/ghi. Kiểm tra quyền thực tế của cả thư mục cha, file và bản sao; quyền file chặt nhưng thư mục cha mở rộng vẫn có thể làm lộ artifact.

### JFR recording

Với JVM đang chạy, `jcmd` có thể điều khiển JFR:

~~~bash
jcmd <pid> JFR.start name=Incident settings=default duration=10m filename=/secure-evidence/incident.jfr
jcmd <pid> JFR.check name=Incident
jcmd <pid> JFR.dump name=Incident filename=/secure-evidence/incident-partial.jfr
~~~

Thay `<pid>` và đường dẫn bằng giá trị của môi trường. `JFR.dump` ghi dữ liệu ra file trong khi recording tiếp tục chạy. Dùng `settings=profile` khi có câu hỏi cần event chi tiết và giới hạn thời gian thu thập. Trên JDK 27, bộ lọc JFR mặc định đã hoạt động; filter riêng của tổ chức phải được cấu hình khi JVM khởi chạy.

### Thread dump

Thu một số snapshot cách nhau vài giây để so sánh:

~~~bash
jcmd <pid> Thread.print -l > /secure-evidence/threads-01.txt
jcmd <pid> Thread.print -l > /secure-evidence/threads-02.txt
~~~

Với workload có nhiều virtual threads, có thể tạo file JSON:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json /secure-evidence/threads.json
~~~

Thread dump JSON hữu ích cho phân tích tự động nhưng vẫn là dữ liệu nhạy cảm. Đảm bảo output được ghi trực tiếp vào vùng staging hạn chế truy cập, không đi qua CI log hoặc thư mục công khai.

### Heap dump

Chỉ sau khi xác định cần phân tích object graph và được phê duyệt:

~~~bash
jcmd <pid> GC.heap_dump filename=/secure-evidence/heap.hprof
~~~

Lệnh này có impact cao và có thể yêu cầu Full GC. Không gửi heap dump qua email, chat hoặc issue tracker. Nếu cần hỗ trợ từ bên ngoài, ưu tiên báo cáo đã lọc, histogram hoặc phần trích xuất nhỏ hơn nếu vẫn đủ giải quyết vấn đề.

## 5. Redaction các artifact ngoài JFR

JFR In-Process Data Redaction không làm sạch thread dump, heap dump, GC log, application log hoặc output diagnostic command. Các artifact đó cần được kiểm tra và redaction riêng trước khi chuyển khỏi vùng thu thập.

### Những trường nên kiểm tra

- Password, API key, bearer token, refresh token, cookie, session ID và private key.
- JDBC URL, connection string, database username/password, cloud credential và secret từ vault.
- Authorization header, query parameter, request/response payload và dữ liệu form.
- Email, số điện thoại, địa chỉ, account ID, tenant ID và dữ liệu cá nhân.
- Hostname, internal IP, bucket name, đường dẫn file, tên cluster và topology không cần chia sẻ.
- Thread name, task name, correlation ID hoặc exception message nếu chúng chứa định danh người dùng.
- Custom JFR event fields, application log fields và giá trị do diagnostic agent tự ghi.

### Giữ giá trị chẩn đoán

Redaction tốt loại bỏ giá trị nhạy cảm nhưng giữ lại cấu trúc cần để phân tích:

- Giữ timestamp, duration, event type, class/method và quan hệ stack khi không nhạy cảm.
- Thay credential bằng placeholder có loại rõ ràng như `[REDACTED_TOKEN]` hoặc `[REDACTED_PASSWORD]`.
- Nếu cần liên kết cùng một người dùng hoặc request qua nhiều file, dùng pseudonym ổn định như `USER_001` hoặc `REQUEST_017`; giữ bảng ánh xạ riêng trong vùng quyền hạn cao hơn.
- Không hash trực tiếp identifier có không gian giá trị nhỏ nếu người nhận có thể dò ngược bằng dictionary. Khi cần pseudonym có thể liên kết, dùng HMAC với key do tổ chức quản lý và giữ key tách khỏi artifact.
- Che query value hoặc payload nhưng giữ tên trường, endpoint template và status code nếu chúng cần để hiểu lỗi.
- Che path/hostname cụ thể nhưng có thể giữ cấu trúc đã chuẩn hóa như `/service/<instance>/config` nếu đủ chẩn đoán.

Không sửa file gốc tại chỗ bằng thay thế chuỗi hoặc thao tác nhị phân tùy tiện. Cách đó có thể làm hỏng JFR/HPROF, thay đổi offset hoặc phá vỡ bằng chứng. Hãy giữ original trong vùng bảo quản hạn chế, tạo derivative đã redaction bằng công cụ hiểu định dạng hoặc bằng báo cáo trích xuất có kiểm soát. Hash riêng original và derivative, ghi rõ quan hệ giữa hai file.

## 6. Bảo vệ nơi lưu trữ và quá trình chuyển giao

### Lưu trữ

- Mã hóa dữ liệu khi lưu trên disk/object storage; quản lý key ở hệ thống riêng, giới hạn người có quyền giải mã.
- Dùng RBAC hoặc ACL theo ticket/incident; chỉ cấp read access cho người cần phân tích.
- Bật audit log cho thao tác đọc, tải xuống, sao chép, đổi quyền và xóa.
- Không để file trong thư mục public, repository source, CI artifact mặc định, chat, email hoặc hệ thống ticket có phạm vi người xem rộng.
- Dùng tên file trung tính, không nhúng email, account ID, token, hostname nhạy cảm hoặc nội dung sự cố có PII.
- Xác định thời hạn lưu ngay khi tạo artifact. Xóa bản tạm và bản sao khi hết hạn theo chính sách, đồng thời tôn trọng legal hold hoặc yêu cầu điều tra đang mở.

### Chuyển giao

Chỉ chuyển qua kênh được tổ chức phê duyệt, có mã hóa khi truyền và xác thực người nhận. Trước khi chuyển:

1. Xác nhận người nhận và mục đích sử dụng.
2. Kiểm tra artifact có đúng file cần thiết và đã redaction theo phạm vi được phép.
3. Tạo hash SHA-256 của từng file.
4. Ghi manifest, người gửi/người nhận, thời điểm và kênh chuyển.
5. Gửi hash qua kênh tin cậy hoặc ký manifest để người nhận có thể xác minh.
6. Yêu cầu người nhận xác nhận hash sau khi tải về.

Ví dụ tính SHA-256:

~~~bash
sha256sum incident.jfr threads.json
~~~

Trên PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\incident.jfr
Get-FileHash -Algorithm SHA256 -LiteralPath .\threads.json
~~~

Hash giúp phát hiện file thay đổi giữa các lần bàn giao; nó không mã hóa file và không thay thế kiểm soát truy cập. Nếu artifact bị thay đổi có chủ đích trong quy trình redaction, tạo hash mới cho derivative và ghi lại hash của original cùng quan hệ chuyển đổi.

## 7. Manifest và chuỗi bàn giao bằng chứng

Chain of custody ghi lại đường đi của bằng chứng từ lúc thu thập, bảo quản, phân tích đến khi chuyển giao hoặc xóa. Mỗi lần có người hoặc hệ thống xử lý artifact, ghi lại ai thực hiện, thời điểm, mục đích và kết quả. Dùng timestamp UTC theo định dạng ISO 8601, đồng bộ clock của hệ thống và giữ nguyên timezone nguồn nếu cần đối chiếu log.

Manifest nên có tối thiểu:

| Trường | Nội dung |
|---|---|
| Evidence ID | Mã duy nhất của artifact |
| Incident/Ticket | Mã sự cố hoặc yêu cầu thu thập |
| Source | Service, môi trường, host alias và PID; chỉ lưu định danh cần thiết |
| Runtime | JDK vendor, version/build, OS và kiến trúc |
| Artifact | Loại file, tên file trung tính, kích thước và định dạng |
| Capture | Công cụ/lệnh đã dùng, thời điểm bắt đầu/kết thúc UTC, người thực hiện |
| Scope | Khoảng thời gian, event hoặc loại dữ liệu được thu |
| Integrity | SHA-256, thời điểm tính hash và công cụ |
| Redaction | Có/không, loại field/pattern đã xử lý, người review và hash derivative |
| Custody | Người giữ, người nhận, thời gian, mục đích và kênh chuyển |
| Retention | Classification, ACL, ngày hết hạn và trạng thái legal hold |

Không đưa secret, raw command-line argument, password, token hoặc nội dung payload vào manifest. Nếu cần lưu lệnh thu thập chính xác, lưu bản đã loại secret hoặc lưu một tham chiếu tới hồ sơ restricted riêng.

Ví dụ manifest dạng văn bản:

~~~text
Evidence-ID: INC-2026-0042-JFR-01
Incident: INC-2026-0042
Source: payments-prod / host-alias-03 / PID 18420
Runtime: OpenJDK 27, build recorded in restricted inventory
Artifact: incident-01.jfr
Capture-UTC: 2026-11-29T03:10:00Z .. 2026-11-29T03:20:00Z
Tool: jcmd JFR.start, settings=default
SHA-256: <digest>
Redaction: JDK 27 JEP 536 defaults; custom key filters; reviewed
Custodian: operator-id-17
Transfer: secure evidence vault, 2026-11-29T03:25:00Z
Retention-Until: 2026-12-29
~~~

Đây chỉ là ví dụ về cấu trúc, không phải dữ liệu incident thật. Với yêu cầu pháp chứng hoặc điều tra có tính pháp lý, tuân theo quy trình của tổ chức và tư vấn pháp lý; không tự xem một manifest đơn giản là bảo đảm admissibility.

## 8. Quy trình thực hành từ lúc thu thập đến khi chia sẻ

### Bước 1: Xác định câu hỏi và phạm vi

Ghi rõ cần chứng minh điều gì: CPU spike, lock contention, GC pause, heap leak, deadlock hay sai cấu hình. Chọn artifact nhỏ nhất có thể trả lời câu hỏi. Nếu chỉ cần thread state, không tạo heap dump.

### Bước 2: Xác định phân loại dữ liệu

Liệt kê nơi secret có thể xuất hiện: JVM args, `-D` properties, environment variables, custom JFR fields, thread names, heap object, log message và diagnostic command output. Kiểm tra liệu JDK 27 JFR redaction mặc định có đủ không; bổ sung key/argument filter khi biết naming convention của tổ chức.

### Bước 3: Chuẩn bị nơi lưu

Tạo evidence directory hạn chế quyền, xác nhận mã hóa, dung lượng, audit và retention. Không dùng đường dẫn tạm mặc định nếu quyền của thư mục đó không đáp ứng chính sách.

### Bước 4: Thu thập có kiểm soát

Chạy `jcmd` với tài khoản được phép trên host của JVM. Ghi timestamp, PID, JDK build và command đã dùng ở dạng không chứa secret. Giới hạn thời gian recording và số lượng snapshot.

### Bước 5: Bảo toàn original

Ngay sau khi tạo file, tính SHA-256, ghi manifest và đặt original vào vùng chỉ đọc hoặc storage có versioning/retention lock phù hợp. Không mở file bằng công cụ tự động gửi telemetry hoặc đồng bộ lên cloud ngoài chính sách.

### Bước 6: Phân tích và tạo derivative

Phân tích original trong môi trường restricted. Nếu cần chia sẻ, tạo bản trích xuất hoặc derivative đã redaction. Giữ timestamp, event type, stack và quan hệ cần thiết; che secret và PII. Không chỉnh sửa original.

### Bước 7: Review trước khi phát hành

Một người khác kiểm tra nội dung derivative, metadata, filename, manifest, hash và phạm vi người nhận. Kiểm tra cả file nén, sidecar, log terminal và output phân tích; secret có thể còn trong bản sao hoặc file trung gian.

### Bước 8: Chuyển giao và kết thúc

Chuyển qua kênh an toàn, xác minh hash ở phía nhận và ghi custody log. Khi hết retention, xóa artifact, derivative và bản sao tạm theo quy trình đã duyệt; ghi nhận việc xóa. Giữ lại manifest tối thiểu theo chính sách kiểm toán nếu được yêu cầu.

## 9. Những lỗi cần tránh

- Nghĩ rằng JFR redaction của JDK 27 che mọi event hoặc mọi secret trong recording.
- Ghi secret vào custom JFR event rồi trông chờ `redact-key` tự nhận diện.
- Dùng `redact-key` mà quên `redact-argument`, hoặc ngược lại.
- Bỏ dấu `+` khi thêm filter và vô tình thay thế bộ lọc mặc định.
- Dùng `none` để lấy dữ liệu thô mà không có quy trình phê duyệt và bảo vệ tương ứng.
- Dùng `jcmd VM.command_line` hoặc `VM.system_properties` rồi đưa output vào ticket công khai.
- Tạo heap dump khi chỉ cần thread dump hoặc JFR profile.
- Gửi raw HPROF/JFR/thread dump qua email hoặc chat.
- Redact binary file bằng search/replace tùy tiện và làm hỏng cấu trúc.
- Chỉ hash derivative mà không giữ hash original hoặc không ghi quan hệ giữa chúng.
- Dùng một thư mục staging có quyền rộng rồi chỉ khóa file ở bước cuối.
- Giữ artifact vô thời hạn vì “có thể cần lại”.

## 10. Checklist trước khi chuyển artifact ra khỏi môi trường nguồn

- [ ] Đã ghi rõ incident, câu hỏi kỹ thuật và lý do cần từng artifact.
- [ ] Đã dùng tài khoản thu thập có quyền tối thiểu và đúng PID.
- [ ] Đã kiểm tra JDK 27 JFR redaction mặc định và filter tùy chỉnh cần thiết.
- [ ] Đã xác minh filter bằng dữ liệu giả, không dùng secret production làm test.
- [ ] Đã kiểm tra custom JFR event, process-start event và security-property event ngoài phạm vi redaction.
- [ ] Đã phân loại thread dump, heap dump, GC log, application log và diagnostic command output.
- [ ] Đã tránh heap dump nếu artifact ít nhạy cảm hơn đủ trả lời câu hỏi.
- [ ] Original được giữ nguyên trong storage hạn chế, không redaction tại chỗ.
- [ ] Derivative đã được redaction và review; diagnostic value vẫn được giữ.
- [ ] Mỗi file có SHA-256 và manifest với timestamp UTC.
- [ ] Storage và kênh chuyển giao được mã hóa, có ACL và audit.
- [ ] Người nhận đã được xác minh và chỉ nhận đúng artifact cần thiết.
- [ ] Retention, legal hold và quy trình xóa đã được ghi nhận.

## Kết luận

JFR, thread dump, heap dump, GC log và application log đều có thể chứa dữ liệu nhạy cảm ở mức khác nhau. JDK 27 cải thiện an toàn bằng JEP 536: JFR che một số command-line arguments và giá trị ban đầu của environment variables/system properties ngay trong tiến trình. Phạm vi đó không bao gồm mọi event, custom payload, heap dump, thread dump hoặc application log. Vì vậy, cần kết hợp thu thập tối thiểu, quyền truy cập hạn chế, redaction theo định dạng, mã hóa, retention ngắn, hash và manifest chuỗi bàn giao. Mục tiêu là giữ lại đủ cấu trúc và thời gian để chẩn đoán, đồng thời chỉ để lộ đúng phần dữ liệu mà người nhận cần.

## Tài liệu tham khảo

- [JEP 536 — JFR In-Process Data Redaction, JDK 27](https://openjdk.org/jeps/536)
- [Oracle Java SE 27 — The java Command, FlightRecorderOptions redaction filters](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Oracle Java SE 27 Troubleshooting Guide — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Memory Leaks and Heap Dumps](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java SE 27 Core Libraries — Virtual Threads and Thread Dumps](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [Oracle Java SE 27 — JFR API Programmer's Guide](https://docs.oracle.com/en/java/javase/27/jfapi/index.html)
- [NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final)
- [NIST CSRC Glossary — Chain of Custody](https://csrc.nist.gov/glossary/term/chain_of_custody)
