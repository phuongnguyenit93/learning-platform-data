# Bảo vệ dữ liệu nhạy cảm trong dump và bản ghi chẩn đoán

Dump và bản ghi chẩn đoán giúp điều tra sự cố JVM, nhưng chúng cũng có thể chứa dữ liệu nhạy cảm được process xử lý. Heap dump và core dump có thể lưu nội dung bộ nhớ; thread dump có thể tiết lộ tên thread, stack, lock và ngữ cảnh vận hành; JFR có thể ghi lại sự kiện runtime, stack trace và metadata; log, GC log và support bundle có thể chứa đường dẫn, endpoint, cấu hình hoặc thông tin do ứng dụng ghi ra. Một artifact được tạo để debug vì thế phải được xem như dữ liệu nhạy cảm cho tới khi được phân loại và bảo vệ.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, điều tra sự cố cạn tài nguyên thường cần heap dump, thread dump, JFR, GC log hoặc core dump. Bảo vệ các artifact này là một phần của quản lý resource lifecycle: kiểm soát ai được tạo và đọc chúng, lưu ở đâu, truyền bằng cách nào, giữ trong bao lâu và xóa ra sao. Mục tiêu là giữ đủ bằng chứng kỹ thuật để tìm nguyên nhân mà không làm lộ dữ liệu ứng dụng hoặc tạo thêm rủi ro trong lúc xử lý sự cố.

## 1. Vì sao dump và bản ghi chẩn đoán nhạy cảm?

Một process Java có thể đồng thời giữ dữ liệu của nhiều request và tenant. Khi capture trạng thái process, artifact có thể chứa dữ liệu không liên quan đến sự cố nhưng đang tồn tại trong memory hoặc log buffer.

Rủi ro không chỉ nằm ở nội dung trực tiếp. Artifact còn có thể tiết lộ:

- Tên service, hostname, IP, port và topology.
- Đường dẫn filesystem, tên file và cấu trúc deployment.
- Tên class, package, method và phiên bản thư viện.
- SQL, query plan, table/column name và transaction context.
- Thread name, lock owner, queue state và lịch sử call.
- JVM flags, system properties và environment metadata.
- Thời điểm hoạt động, tenant/workload class và mô hình tải.

Không mặc định rằng artifact chỉ chứa dữ liệu kỹ thuật vô hại. Phân loại theo khả năng tiết lộ nội dung và cấu trúc hệ thống trước khi lưu hoặc chia sẻ.

## 2. Phân loại các artifact thường gặp

| Artifact | Nội dung chính | Rủi ro cần lưu ý |
|---|---|---|
| Heap dump (HPROF) | Object graph và dữ liệu heap | String, object, request payload, token, PII |
| Core dump | Bộ nhớ process và trạng thái native | Có thể chứa cả heap, native memory, secret và dữ liệu đang xử lý |
| Thread dump | Thread, stack, monitor và lock | Tên thread, class, method, endpoint hoặc chuỗi trong diagnostic output |
| JFR recording | Sự kiện JVM, allocation, thread, I/O và stack | Metadata runtime, stack, file/network details và custom event fields |
| GC log | Chu kỳ GC, heap/region và pause | Runtime metadata, đường dẫn, cấu hình hoặc JVM arguments nếu được bundle |
| Application log | Sự kiện do ứng dụng ghi | Token, request data, SQL parameter và exception message |
| Support bundle | Nhiều log, config, dump và metadata | Tập hợp nhiều nguồn nhạy cảm với phạm vi khó nhận biết |

Cùng một tên file không bảo đảm cùng mức độ nhạy cảm. Nội dung phụ thuộc JDK, collector, profiler, custom event, logging framework và cách ứng dụng ghi dữ liệu.

## 3. Heap dump có thể chứa dữ liệu ứng dụng nguyên bản

Heap dump mô tả object graph tại thời điểm capture. Nếu một String chứa access token, session cookie, email, số điện thoại, nội dung request hoặc thông tin khách hàng vẫn còn được tham chiếu, dữ liệu đó có thể xuất hiện trong dump.

Heap dump cũng có thể chứa:

- Byte array hoặc char array chứa payload.
- Object giữ credential hoặc key material.
- Cache entry và session state.
- JDBC parameter, query string hoặc response buffer.
- Queue task chứa request context.
- Object đã được đánh dấu để xử lý nhưng vẫn còn reachable.

Không thể dựa vào việc ứng dụng đã trả response để kết luận dữ liệu không còn trong heap. Object có thể còn được cache, giữ bởi thread-local, queue hoặc reference khác.

## 4. Core dump có phạm vi rộng hơn heap dump

Core dump thường lưu ảnh bộ nhớ và trạng thái process khi crash. Với JVM, artifact có thể chứa heap, native memory, thread stacks, direct buffers, TLS/native library state và nhiều vùng nhớ khác.

Core dump có thể tiết lộ dữ liệu mà heap dump không bao phủ đầy đủ, chẳng hạn native buffer hoặc trạng thái thư viện C/C++. Vì vậy, coi core dump là artifact có độ nhạy cảm rất cao và hạn chế truy cập nghiêm ngặt.

Không dùng công cụ text redaction thông thường trên core dump. Nếu cần phân tích, dùng môi trường forensic được kiểm soát và giữ nguyên bản gốc.

## 5. Thread dump cũng có thông tin cần bảo vệ

Thread dump thường hiển thị tên thread, trạng thái, stack frames, monitor và lock. Bản dump tiêu chuẩn thường không in toàn bộ local variable hay nội dung object trên stack, nhưng vẫn có thể tiết lộ:

- Tên thread có chứa tenant, user hoặc job identifier.
- Tên class, method và package nội bộ.
- Đường dẫn file hoặc tên endpoint được nhúng trong stack.
- Lock/monitor owner và quan hệ giữa các thread.
- SQL hoặc thông tin nhạy cảm nếu thư viện đưa chúng vào thread name, exception hoặc diagnostic text.

Thread dump thường ít dữ liệu payload hơn heap/core dump, nhưng không nên mặc định là công khai. Áp dụng access control và retention giống các artifact vận hành khác.

## 6. JFR và profiler recording có thể chứa gì?

Java Flight Recorder ghi các event runtime như thread scheduling, allocation, GC, lock contention, I/O và stack trace tùy settings. Custom JFR events do ứng dụng hoặc thư viện tạo có thể ghi thêm field riêng.

Các event có thể tiết lộ:

- Class và method stack.
- Thread name và thread group.
- File path, socket peer hoặc hostname tùy event.
- Allocation size và loại object.
- Timing, lock contention và runtime behavior.
- Custom event field do code ứng dụng cung cấp.

JFR không mặc định là bản sao đầy đủ của mọi request payload. Tuy vậy, phải xem chính xác event settings và custom event schema đang bật; không giả định recording không thể chứa dữ liệu nhạy cảm.

## 7. GC log thường ít nhạy cảm hơn nhưng vẫn cần kiểm tra

GC log chủ yếu ghi thời điểm, loại collection, heap region, pause duration, worker count và các thông tin quản trị JVM. Bản thân GC log thường không phải nơi lưu request body.

Rủi ro có thể xuất hiện khi:

- JVM arguments hoặc system properties được gom vào support bundle.
- File path, hostname hoặc container metadata bị ghi kèm.
- Custom logging trộn application context vào cùng file.
- Log collector thêm environment hoặc labels có dữ liệu nhạy cảm.

Không gộp GC log với toàn bộ startup environment rồi chia sẻ như một file vô hại. Kiểm tra bundle trước khi chuyển ra ngoài.

## 8. Application log và exception message là nguồn rò rỉ phổ biến

Dump không phải nguồn duy nhất. Log debug hoặc exception có thể ghi trực tiếp dữ liệu nhạy cảm:

- Authorization header, cookie hoặc bearer token.
- Password, API key và connection string.
- Request/response body.
- SQL statement kèm parameter.
- File path, user input và object toString().
- Exception message do remote service trả về.

Dùng allowlist cho field log. Ghi error category, operation name, duration, payload size hoặc checksum thay vì nội dung. Redact tại điểm phát sinh trước khi dữ liệu đi vào log pipeline.

## 9. Secret có thể xuất hiện trong JVM arguments và environment

Không truyền password hoặc token qua command-line argument như -Ddb.password=... nếu có thể tránh. JVM command line có thể được đọc bởi công cụ quản trị, process inspection hoặc đưa vào support bundle.

Environment variable cũng có thể bị thu thập bởi diagnostic scripts, container inspection hoặc crash-support tooling. Dùng secret manager/file mount với quyền hạn phù hợp và tránh dump toàn bộ environment vào log.

Nếu cần thu thập JVM flags, lọc bỏ các argument có giá trị nhạy cảm trước khi export. Tên flag có thể hữu ích để điều tra; secret value thường không cần thiết.

## 10. Data classification cho diagnostic artifacts

Có thể dùng một phân loại nội bộ đơn giản:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Operational metadata | GC pause, heap size, pool count | Hạn chế theo quyền vận hành |
| Internal topology | Hostname, IP, path, service graph | Chỉ chia sẻ với nhóm được phép |
| Confidential runtime data | Thread dump, JFR, support bundle | Lưu trong khu vực chẩn đoán kiểm soát |
| Highly sensitive memory image | Heap dump, core dump | Break-glass access, mã hóa và retention ngắn |
| Regulated/customer data | PII, payment data, credential | Áp dụng policy dữ liệu tương ứng, hạn chế tối đa và audit |

Phân loại thực tế phải theo data policy của tổ chức. Nếu chưa biết artifact có chứa loại dữ liệu nào, chọn mức bảo vệ cao hơn cho đến khi kiểm tra xong.

## 11. Giảm dữ liệu nhạy cảm ngay từ nguồn

Cách an toàn nhất là không đưa secret và payload nhạy cảm vào object hoặc log không cần thiết.

Thực hành ở tầng ứng dụng:

- Không giữ credential trong object sống lâu hơn thao tác cần thiết.
- Không cache request/response body nếu không có nhu cầu rõ.
- Không log secret hoặc full payload.
- Xóa/ghi đè buffer nhạy cảm khi API và ownership semantics cho phép.
- Tránh đưa token vào thread name, metric label, baggage hoặc exception message.
- Dùng reference tới secret manager thay vì copy secret qua nhiều object.
- Giới hạn thời gian sống của session, credential và temporary state.

Xóa reference không bảo đảm byte trong heap được ghi đè ngay; GC và memory reuse không phải cơ chế secure erase. Với key material có yêu cầu xóa an toàn, dùng API và kiến trúc quản lý key chuyên biệt.

## 12. Redaction không thay thế kiểm soát artifact gốc

Redaction có thể hữu ích với text logs hoặc bản trích xuất đã được chọn lọc. Nhưng heap dump và core dump là binary object/memory image; không thể áp dụng regex text rồi kết luận artifact đã an toàn.

Với binary dump:

- Giữ nguyên bản gốc trong vùng bảo vệ.
- Phân tích trong môi trường kiểm soát.
- Tạo bản trích xuất đã chọn lọc nếu cần chia sẻ.
- Redact dữ liệu trong bản trích xuất theo schema đã biết.
- Kiểm tra lại output sau redaction.
- Không phát tán raw dump chỉ vì đã xóa một vài chuỗi nhìn thấy được.

Một số tool có thể xuất object hoặc bảng dữ liệu từ heap analyzer, nhưng bản export vẫn có thể chứa thông tin nhạy cảm. Cần kiểm tra trước khi chia sẻ.

## 13. Tạo dump chỉ khi có nhu cầu và có quyền

Heap dump hoặc core dump có thể tạo I/O lớn, tốn disk và ảnh hưởng latency. Diagnostic capture cần có admission control và quyền rõ ràng.

Một policy nên xác định:

- Ai được yêu cầu capture.
- Loại artifact nào được phép tạo.
- Process/instance mục tiêu.
- Lý do và incident/ticket reference.
- Giới hạn số capture đồng thời.
- Dung lượng còn trống tối thiểu.
- Nơi lưu và retention.
- Người chịu trách nhiệm phân tích và xóa.

Không mở một endpoint heap dump công khai hoặc cho mọi user gọi. Diagnostic API phải được bảo vệ bằng authentication, authorization, network policy và audit.

## 14. Capture trong OOM cần chuẩn bị trước

Có thể bật heap dump tự động khi JVM gặp OutOfMemoryError:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-diagnostics
~~~

Đường dẫn phải tồn tại hoặc được JVM hỗ trợ tạo theo đúng version, writable và có đủ dung lượng. Mount nên được chuẩn bị từ lúc container khởi động, không chờ OOM mới tạo directory.

Heap dump có thể không hoàn tất nếu filesystem đầy, process bị kill hoặc JVM không còn khả năng thực hiện thao tác. Cần có cảnh báo dung lượng và policy xử lý artifact sau khi capture.

## 15. Capture thủ công bằng jcmd

Một số lệnh HotSpot thường dùng:

~~~text
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
jcmd <pid> Thread.print -l
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-diagnostics/incident.jfr
~~~

Lệnh và option có thể khác theo JDK version, quyền attach và runtime configuration. Kiểm tra jcmd help hoặc help của command tương ứng trên đúng JVM.

Không redirect output vào thư mục tạm không kiểm soát. Tạo artifact trong directory đã có owner, permission, quota và retention policy.

## 16. Giới hạn JFR recording

JFR recording dài có thể tích lũy nhiều event. Đặt duration, max size, max age và event settings phù hợp với incident.

Ví dụ minh họa:

~~~text
-XX:StartFlightRecording=name=runtime,settings=profile,duration=10m,filename=/secure-diagnostics/runtime.jfr,maxsize=256m
~~~

Cú pháp và option hỗ trợ phụ thuộc JDK/JFR version. Dùng settings đã kiểm tra; chỉ bật event cần cho câu hỏi điều tra. Với custom event, review field schema để tránh ghi request body, token hoặc dữ liệu cá nhân.

Nếu dùng recording liên tục dạng disk repository, cần quản lý repository path và cleanup khi recording kết thúc.

## 17. Thread dump và GC log cũng cần path có kiểm soát

Đặt diagnostics directory riêng với permission chặt. Ví dụ Linux:

~~~text
install -d -m 0700 -o app -g app /secure-diagnostics
umask 077
jcmd <pid> Thread.print -l > /secure-diagnostics/threads.txt
~~~

Lệnh minh họa giả định process chạy dưới user app và user hiện tại có quyền phù hợp. umask 077 giúp file mới chỉ có quyền cho owner theo mode tạo file; cần kiểm tra mode thực tế và ACL của filesystem.

Với JDK 9+ có thể cấu hình GC log rotation:

~~~text
-Xlog:gc*:file=/secure-diagnostics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Cú pháp logging và quyền file cần xác minh trên JDK cụ thể. Rotation giới hạn dung lượng log nhưng không tự xử lý retention của bản sao đã export.

## 18. Quyền file và directory

Trên Linux, directory chứa dump nên chỉ cho user/group vận hành được phép truy cập. File nhạy cảm nên có quyền tối thiểu, ví dụ owner read/write, không world-readable.

Cần xem xét:

- User/group chạy JVM.
- umask.
- POSIX permissions và ACL.
- Kubernetes runAsUser, runAsGroup, fsGroup.
- Volume driver và permission propagation.
- Sidecar hoặc agent có quyền đọc volume.
- Backup/agent có tự copy file ra ngoài không.

Không dùng chmod 777 để khắc phục lỗi ghi dump. Sửa ownership/mount permission theo đúng service account và nguyên tắc least privilege.

## 19. Tách diagnostics volume khỏi scratch và application logs

Dùng thư mục/volume riêng cho diagnostics giúp đặt quyền, quota và retention khác với file tạm.

Ví dụ phân vùng:

- /work: scratch files có thể tái tạo.
- /logs: application logs theo policy.
- /secure-diagnostics: heap/core/thread dump và JFR.
- /cache: cache có thể rebuild.

Không để cleanup job xóa toàn bộ diagnostics khi dọn scratch. Nếu dùng Kubernetes emptyDir, nhớ rằng volume có vòng đời Pod; nếu cần giữ artifact qua Pod replacement, phải upload sang storage được quản lý hoặc dùng volume phù hợp.

## 20. Encryption at rest

Dump và recording nên được lưu trên storage có encryption at rest theo policy của tổ chức. Có thể dùng encryption ở lớp volume, filesystem, block device hoặc object storage.

Đảm bảo:

- Key được quản lý bởi KMS/secret management phù hợp.
- Quyền decrypt tách biệt với quyền đọc metadata.
- Key rotation và revocation có quy trình.
- Snapshot và backup cũng được mã hóa.
- Artifact export không rơi vào bucket hoặc disk không mã hóa.
- Temporary staging copies có cùng mức bảo vệ.

Encryption at rest không ngăn người có quyền đọc file sau khi volume đã được mount/decrypt. Vẫn cần RBAC, host access control và audit.

## 21. Encryption in transit khi chuyển artifact

Khi upload dump tới object storage hoặc forensic environment, dùng transport mã hóa như TLS và xác thực endpoint. Với hệ thống nội bộ, dùng mTLS hoặc cơ chế identity tương đương khi phù hợp.

Không gửi raw dump qua email, chat, public file sharing hoặc ticket attachment nếu những kênh đó không được phê duyệt cho dữ liệu nhạy cảm.

Trước khi upload, xác minh đích, bucket/project, encryption policy, access policy và retention. Không dùng link public hoặc signed URL có thời hạn dài.

## 22. Quyền truy cập và break-glass workflow

Heap/core dump thường cần quyền truy cập cao hơn dashboard metrics. Dùng role riêng:

- Application operator: có thể yêu cầu capture nhưng không nhất thiết được tải raw dump.
- Incident responder: được cấp quyền đọc trong thời gian incident.
- Forensic analyst: được phân quyền truy cập môi trường phân tích.
- Storage administrator: quản lý backend nhưng không mặc định có quyền giải mã nội dung nếu mô hình hỗ trợ tách quyền.

Break-glass access cần lý do, người phê duyệt theo policy, thời hạn và audit trail. Thu hồi quyền sau khi incident kết thúc.

Không dùng shared account hoặc credential dùng chung để tải dump.

## 23. Audit mọi thao tác với artifact

Ghi nhận:

- Ai yêu cầu capture.
- Ai phê duyệt và lý do.
- Process/Pod/instance được capture.
- Artifact type, path hoặc object ID.
- Thời gian tạo và kích thước.
- Ai đọc, tải xuống, copy hoặc phân tích.
- Artifact được chuyển tới đâu.
- Thời điểm và kết quả xóa.

Audit log nên lưu ở hệ thống có quyền truy cập tách biệt với artifact. Không ghi nội dung dump hoặc secret vào audit record; ghi identifier và metadata cần thiết.

## 24. Kiểm tra support bundle trước khi chia sẻ

Support bundle thường gom nhiều nguồn: JVM flags, environment, system properties, thread dump, GC log, application log, config và network diagnostics.

Trước khi gửi:

1. Liệt kê file và loại dữ liệu trong bundle.
2. Kiểm tra command line, environment và config.
3. Tìm token, password, cookie, private key và connection string.
4. Kiểm tra request/response body và SQL parameter.
5. Loại file không liên quan hoặc không cần thiết.
6. Redact bản text có thể xử lý an toàn.
7. Giữ raw source trong vùng bảo vệ.
8. Review lại archive sau khi đóng gói.
9. Xác minh người nhận và kênh truyền.
10. Ghi lại thời hạn retention và yêu cầu xóa.

Không chỉ đổi tên file hoặc xóa một log rồi coi bundle đã được làm sạch.

## 25. Không đưa raw dump lên dịch vụ phân tích công khai

Heap dump và core dump có thể chứa dữ liệu khách hàng, credential hoặc key material. Không upload vào website analyzer, public issue tracker, forum, chat hoặc dịch vụ AI bên ngoài nếu chưa được tổ chức cho phép và chưa có cơ chế bảo vệ phù hợp.

Dùng tool phân tích đã được phê duyệt trong môi trường cô lập. Nếu cần hỗ trợ bên ngoài, tạo bản trích xuất tối thiểu đã được kiểm tra và tuân theo data-sharing policy.

## 26. Phân tích trong forensic workspace cô lập

Một môi trường phân tích nên có:

- Identity riêng cho analyst.
- Network egress hạn chế.
- Disk mã hóa và quota đủ lớn.
- Không mount production credentials.
- Không tự động đồng bộ file tới cloud cá nhân.
- Tool và plugin đã được phê duyệt.
- Audit truy cập và thao tác.
- Cleanup workspace sau khi kết thúc.

Heap analyzer có thể tạo index, temporary database hoặc cache từ dump. Những file phát sinh này cũng có thể chứa object data và cần cùng mức bảo vệ như artifact gốc.

Không copy dump vào laptop cá nhân chỉ vì công cụ phân tích cài sẵn ở đó.

## 27. Giữ bản gốc và tạo bản phân tích riêng

Khi cần bảo toàn bằng chứng, lưu raw artifact ở chế độ read-only hoặc immutable storage theo policy. Tạo working copy cho phân tích.

Có thể ghi checksum SHA-256 khi capture và sau khi transfer:

~~~text
sha256sum heap.hprof
~~~

So sánh checksum để phát hiện lỗi hoặc thay đổi trong quá trình chuyển. Checksum chứng minh nội dung khớp, không chứng minh artifact không chứa dữ liệu nhạy cảm hoặc người nhận có quyền đọc.

Không sửa trực tiếp bản gốc để redact. Ghi lại nguồn, checksum, thời gian và thao tác tạo bản trích xuất.

## 28. Retention phải có thời hạn

Không giữ dump vô thời hạn chỉ vì chúng hữu ích cho debug. Đặt retention theo:

- Mục tiêu điều tra.
- Mức nhạy cảm của dữ liệu.
- Thời gian cần tái hiện hoặc review sự cố.
- Quy định pháp lý và hợp đồng.
- Yêu cầu audit/evidence preservation.
- Dung lượng storage và backup.

Một policy có thể giữ raw dump trong thời gian ngắn, bản trích xuất đã redact lâu hơn và metrics aggregate theo retention riêng. Thời hạn thực tế phải theo data policy, không dùng một số ngày chung cho mọi artifact.

## 29. Xóa artifact và bản sao phát sinh

Khi hết retention, phải xóa artifact khỏi tất cả nơi đã copy:

- Diagnostics volume.
- Staging directory.
- Object storage.
- Forensic workspace.
- Local download/cache.
- Backup hoặc snapshot theo lifecycle policy.
- Support bundle và ticket attachment.

Xóa file bằng rm hoặc xóa object không luôn đồng nghĩa dữ liệu vật lý bị ghi đè ngay, đặc biệt trên SSD, copy-on-write filesystem và object storage có versioning. Dùng encryption và key lifecycle để hỗ trợ crypto-erasure khi backend cho phép; tuân theo quy trình secure deletion của storage provider.

Ghi lại kết quả xóa và các bản sao còn chịu retention/legal hold.

## 30. Xử lý artifact khi Pod/container bị thay thế

Nếu dump được ghi vào emptyDir hoặc writable layer, artifact có thể mất khi Pod bị xóa hoặc node bị thay thế. Nếu ghi trực tiếp lên PV, dữ liệu có thể tồn tại lâu hơn nhưng cần quản lý access và retention.

Một luồng an toàn:

1. Capture vào diagnostics volume có giới hạn.
2. Kiểm tra file đã hoàn tất và kích thước hợp lý.
3. Tạo checksum.
4. Upload qua kênh mã hóa tới storage đã phê duyệt.
5. Xác minh checksum và object policy.
6. Ghi audit metadata.
7. Xóa local copy khi policy cho phép.

Không xóa local artifact trước khi upload được xác minh nếu cần giữ bằng chứng.

## 31. Kubernetes controls cho diagnostics

Trong Kubernetes, bảo vệ diagnostics bằng nhiều lớp:

- Dedicated volume mount chỉ vào container cần thiết.
- SecurityContext với runAsNonRoot, runAsUser và quyền phù hợp.
- Read-only root filesystem, chỉ mount writable diagnostics path.
- Ephemeral-storage request/limit và emptyDir sizeLimit.
- NetworkPolicy hạn chế đường upload.
- RBAC hạn chế exec, ephemeral container và access tới Pod filesystem.
- ServiceAccount quyền tối thiểu.
- Secret không mount vào forensic sidecar nếu không cần.
- Audit Kubernetes API và storage access.

emptyDir không tự mã hóa dữ liệu. Cần xác minh encryption at rest ở node disk hoặc storage backend và cách node administrator có thể truy cập volume.

## 32. Diagnostic endpoint và management interface

Endpoint tạo heap dump, thread dump hoặc JFR recording là thao tác có rủi ro. Bảo vệ bằng:

- Authentication mạnh.
- Authorization theo role.
- Network restriction.
- Rate limit và concurrency cap.
- Request reason/incident reference.
- Audit log.
- Disk-space preflight.
- Timeout và cancellation policy.
- Không expose trực tiếp qua public ingress.

JMX, actuator endpoint hoặc admin API có thể cho phép đọc thông tin process và kích hoạt diagnostic action. Chỉ bind vào interface cần thiết, dùng TLS/authentication và không mở port quản trị ra Internet.

## 33. Dump có thể làm sự cố tài nguyên nghiêm trọng hơn

Heap dump và core dump có thể gây I/O lớn, tăng disk usage và kéo dài thời gian process phục hồi. Capture khi heap gần đầy có thể cần disk đủ lớn và làm tăng latency.

Trước khi capture, kiểm tra:

- Free bytes và inode.
- Volume quota và Pod ephemeral-storage limit.
- Dung lượng dump dự kiến.
- Có dump khác đang chạy không.
- CPU/I/O headroom.
- Process có đang trong OOM hoặc shutdown path không.
- Có thể capture ở replica khác hoặc staging reproduction không.

Nếu disk budget không đủ, ưu tiên metrics, logs, JFR bounded hoặc thread dump theo câu hỏi điều tra. Không bắt đầu nhiều heap dump đồng thời trên mọi replica.

## 34. Incident workflow bảo vệ dữ liệu

Một workflow mẫu:

1. Xác định câu hỏi điều tra và loại artifact tối thiểu cần thiết.
2. Xác minh người yêu cầu và quyền capture.
3. Chọn process/replica và thời điểm ít ảnh hưởng nhất có thể.
4. Kiểm tra disk, quota và diagnostics directory.
5. Capture với permission và naming policy.
6. Ghi audit metadata và checksum.
7. Upload tới forensic storage được mã hóa.
8. Xác minh checksum, ACL và retention.
9. Phân tích trên workspace cô lập.
10. Tạo bản trích xuất đã chọn lọc nếu cần chia sẻ.
11. Thu hồi quyền tạm thời và xóa working copies.
12. Xóa raw artifact khi hết retention hoặc legal hold.

Nếu có dấu hiệu lộ credential, xử lý rotation/revocation theo incident procedure; xóa dump không làm credential đã lộ trở nên an toàn trở lại.

## 35. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi heap dump chỉ là dữ liệu kỹ thuật | Lộ token, PII hoặc payload | Phân loại như memory image nhạy cảm |
| Cho phép mọi user gọi heap dump endpoint | Capture và đọc dữ liệu trái phép | RBAC, network restriction và audit |
| Ghi dump vào thư mục world-readable | User/container khác có thể đọc | Directory/file permission tối thiểu |
| Upload raw dump lên public analyzer | Dữ liệu rời khỏi vùng kiểm soát | Forensic workspace được phê duyệt |
| Chỉ redact text log rồi chia sẻ bundle | Binary dump vẫn còn dữ liệu | Review từng artifact type |
| Dùng regex trên HPROF/core | Corrupt file hoặc tạo cảm giác an toàn giả | Giữ raw, phân tích và export có chọn lọc |
| Ghi secret trong JVM arguments | Secret xuất hiện trong diagnostics | Secret manager và filter arguments |
| Giữ dump vô thời hạn | Rủi ro lộ dữ liệu và storage tăng | Retention và deletion policy |
| Chỉ xóa bản local | Bản sao backup/upload vẫn còn | Inventory toàn bộ copies |
| Dùng emptyDir như storage mã hóa | Node disk có thể vẫn truy cập được | Xác minh encryption at rest |
| Capture đồng thời nhiều dump | Disk/I/O exhaustion | Admission control và capture budget |
| Không audit download | Không truy vết được ai đã đọc | Audit capture/read/export/delete |

## 36. Checklist review

- [ ] Đã phân loại heap dump, core dump, thread dump, JFR, GC log và support bundle.
- [ ] Artifact chưa kiểm tra được coi là dữ liệu nhạy cảm.
- [ ] Không ghi secret/payload vào log, thread name, baggage hoặc custom JFR event.
- [ ] JVM arguments và environment được lọc trước khi export.
- [ ] Diagnostic capture chỉ dành cho role được phép.
- [ ] Có rate limit, concurrency cap và disk preflight.
- [ ] Diagnostics path có owner, permission và quota phù hợp.
- [ ] Storage được mã hóa at rest và transfer dùng kênh mã hóa.
- [ ] Raw dump không được upload tới dịch vụ công khai chưa phê duyệt.
- [ ] Forensic workspace cô lập và không có production credentials.
- [ ] Bản gốc được giữ nguyên; bản phân tích/redacted là bản riêng.
- [ ] Checksum được ghi và xác minh khi transfer.
- [ ] Support bundle được review trước khi chia sẻ.
- [ ] Access, download, copy và delete được audit.
- [ ] Retention có thời hạn và bao gồm backup/staging copies.
- [ ] Xóa artifact theo quy trình storage provider, không chỉ xóa file local.
- [ ] Kubernetes volume, RBAC, NetworkPolicy và service account được giới hạn.
- [ ] Capture không làm cạn disk, inode hoặc I/O budget của process/node.
- [ ] Credential bị lộ được revoke/rotate theo incident procedure.

Dump và bản ghi chẩn đoán là công cụ quan trọng để tìm nguyên nhân sự cố, nhưng chúng có thể chứa dữ liệu ứng dụng và bí mật vận hành. Hãy giới hạn loại artifact được capture, bảo vệ raw file bằng quyền tối thiểu và encryption, phân tích trong workspace cô lập, kiểm soát mọi lần đọc/chuyển giao và xóa cả các bản sao khi hết retention. Việc bảo vệ phải bắt đầu trước lúc tạo dump và tiếp tục tới khi artifact cùng các bản sao được xử lý xong.

