# Bảo vệ JMX, tệp dump, bản ghi và cấu hình chứa bí mật

## 1. Vì sao dữ liệu chẩn đoán JVM cần được bảo vệ?

JVM cung cấp nhiều giao diện và artifact giúp vận hành, giám sát và điều tra sự cố: JMX, thread dump, heap dump, core dump, Java Flight Recorder (JFR), GC log, application log và các file cấu hình. Những dữ liệu này có thể tiết lộ trạng thái nội bộ của ứng dụng và đôi khi chứa thông tin xác thực hoặc dữ liệu người dùng.

Các rủi ro thường gặp:
- JMX remote mở ra mạng rộng, cho phép người không được phép đọc trạng thái hoặc thực hiện thao tác quản trị.
- Heap/core dump chứa token, session, password, private key hoặc payload còn trong memory.
- JFR, thread dump và log tiết lộ tên host, endpoint, SQL, đường dẫn file, stack và thông tin nghiệp vụ.
- JVM command line, system properties và environment làm lộ secret qua process listing hoặc diagnostic command.
- Password file, truststore, keystore hoặc config file có quyền đọc quá rộng.
- Artifact được sao chép sang máy cá nhân, ticket hoặc object storage mà không có retention và audit.

Bảo vệ dữ liệu chẩn đoán là một phần của vận hành JVM. Cần xác định ai được truy cập, mục đích nào được phép, artifact lưu ở đâu, mã hóa ra sao, giữ bao lâu và cách thu hồi quyền khi điều tra kết thúc.

## 2. Phân loại dữ liệu và mức độ nhạy cảm

| Dữ liệu | Nội dung có thể lộ | Rủi ro chính |
|---|---|---|
| JMX | Metrics, system properties, MBean operations, runtime configuration | Lộ trạng thái hoặc thao tác quản trị trái phép |
| Thread dump | Thread names, stack, lock, class/method, đôi khi context trong message | Lộ kiến trúc, endpoint, thông tin nghiệp vụ |
| Heap dump | Object graph, String, token, session, payload, credential | Lộ dữ liệu lớn và bí mật còn trong heap |
| Core dump | Gần như toàn bộ memory process, registers, native buffers | Lộ secrets, private key và dữ liệu đang xử lý |
| JFR | Stack, event, allocation sample, exception, I/O metadata và custom event | Lộ đường dẫn, endpoint, exception text hoặc payload tùy event |
| GC log | Heap/GC state, process metadata, file path, thời điểm và workload | Lộ topology/vận hành và thông tin cấu hình |
| Application log | Request metadata, SQL, error, identifiers | Lộ PII, token hoặc payload nếu log sai cách |
| JVM config | Flags, properties, paths, endpoints và đôi khi credentials | Credential exposure và thay đổi cấu hình trái phép |
| Keystore/truststore | Private key, certificate và trust anchors | Mạo danh service hoặc phá vỡ xác thực |

Không phải mọi artifact đều có cùng mức nhạy cảm. Heap/core dump thường cần bảo vệ ở mức cao nhất. Tuy nhiên, không nên mặc định thread dump, JFR hoặc GC log là dữ liệu công khai: mức nhạy cảm phụ thuộc event, application logging và runtime configuration.

## 3. Mô hình quyền truy cập: ai cần quyền gì?

### 3.1. Tách vai trò

Một mô hình tối thiểu có thể gồm:
- Application runtime: chỉ có quyền đọc secret cần thiết và ghi log/artifact vào thư mục được chỉ định.
- Monitoring agent: chỉ có quyền đọc các MBean cần cho metrics.
- Operator: được xem dashboard và trạng thái vận hành; không mặc nhiên được tải heap/core dump.
- Incident responder: được cấp quyền tạm thời để lấy và phân tích artifact liên quan.
- Security/platform administrator: quản lý certificate, secret store, network policy, audit và retention.
- Artifact custodian: quản lý nơi lưu dump và quyền chia sẻ theo incident.

Không dùng chung một tài khoản JMX read-write cho ứng dụng, dashboard, operator và người điều tra.

### 3.2. Least privilege

Cấp đúng quyền cần thiết:
- Monitoring chỉ đọc MBean cần thiết.
- Operator chỉ xem dashboard/metrics nếu không cần thao tác MBean.
- JMX write chỉ cấp cho nhóm quản trị được phê duyệt.
- Heap/core dump chỉ cấp cho người điều tra được giao incident.
- Keystore/private key chỉ cấp cho process hoặc secret agent cần dùng.
- Quyền tải artifact có thời hạn và được audit.

Nếu công cụ chỉ hỗ trợ một credential chung, giới hạn network path, bảo vệ secret, ghi audit và cân nhắc proxy/gateway để tách quyền.

### 3.3. Danh tính cá nhân và service identity

Ưu tiên service identity riêng cho từng monitoring system hoặc automation. Không nhúng credential dùng chung vào script shell, image hoặc repository.

Khi nhân sự/agent rời hệ thống, thu hồi account, certificate và secret tương ứng. Quyền truy cập dump phải gắn với incident và tự hết hạn khi công việc hoàn tất.

## 4. JMX hoạt động và bề mặt tấn công

### 4.1. JMX là gì?

Java Management Extensions (JMX) cung cấp MBean để quan sát và quản lý JVM/application. MBean có thể cung cấp:
- Heap/non-heap memory usage.
- Garbage collector count và time.
- Thread count và deadlock detection.
- Class loading và compilation metrics.
- Runtime/system properties.
- MBean do framework hoặc ứng dụng tự đăng ký.
- Operation có thể thay đổi trạng thái hoặc gọi hành động quản trị.

JMX không chỉ là metrics endpoint. Một số MBean cho phép thay đổi cấu hình hoặc gọi operation; vì vậy remote JMX phải được coi là management interface có quyền cao.

### 4.2. Local attach và remote JMX

Local monitoring có thể dùng JMX connector trong process hoặc cơ chế attach của JDK. Remote JMX mở connector qua mạng, thường dùng RMI. Cấu hình remote thường cần xác định registry port và RMI server port để firewall/network policy có thể kiểm soát.

Không nhầm JMX remote với HTTP metrics endpoint. Port JMX/RMI có thể mở quyền truy cập sâu vào runtime và cần được bảo vệ như management plane.

### 4.3. Rủi ro khi mở JMX không bảo vệ

Nếu remote JMX không có authentication hoặc TLS phù hợp, kẻ tấn công có thể:
- Đọc system properties và thông tin runtime.
- Xem topology, class, thread và memory state.
- Gọi operation trên MBean nếu có quyền write.
- Làm thay đổi hành vi hoặc gây gián đoạn JVM.
- Thu thập thông tin giúp tấn công các dependency khác.

Không bind JMX connector ra mọi interface chỉ để dashboard kết nối dễ hơn. Xác định rõ source network và client cần được phép.

## 5. Cấu hình remote JMX an toàn

### 5.1. Xác định port và interface rõ ràng

Ví dụ cấu hình HotSpot remote JMX với port xác định:

~~~bash
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9011
-Djava.rmi.server.hostname=jvm-monitor.internal.example
~~~

Đây chỉ là phần định danh connector và địa chỉ quảng bá. Nó chưa đủ để tạo cấu hình an toàn nếu chưa bật authentication, TLS và network restriction.

java.rmi.server.hostname phải là hostname/IP mà client được phép kết nối và có thể phân giải đúng. Tránh quảng bá địa chỉ public hoặc địa chỉ không thuộc management network.

### 5.2. Bật authentication và TLS

Ví dụ các thuộc tính thường dùng trên HotSpot:

~~~bash
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/run/secrets/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/java/jmxremote.access
-Djavax.net.ssl.keyStore=/run/secrets/jmx-keystore.p12
-Djavax.net.ssl.trustStore=/run/secrets/jmx-truststore.p12
~~~

Tên option, defaults và cách cấu hình phụ thuộc JDK/vendor. Kiểm tra tài liệu của đúng runtime. Không đưa giá trị password thật vào command line hoặc source control; ví dụ placeholder phải được thay bằng secret injection an toàn theo nền tảng. Nếu password của keystore/truststore cần thiết, cấp qua cơ chế secret phù hợp với runtime và không ghi vào log.

TLS bảo vệ confidentiality và integrity trên đường truyền; authentication xác định client. Cần xác minh certificate chain, hostname và truststore. Nếu dùng mutual TLS, cấu hình client certificate và chính sách xác thực tương ứng.

### 5.3. Password file và access file

JMX password file có thể chứa credential dạng văn bản rõ theo cơ chế cấu hình của HotSpot. Vì vậy:
- Tạo file tại secret volume hoặc thư mục chỉ service account đọc.
- Trên Linux, đặt owner đúng user và quyền đọc tối thiểu, ví dụ mode 600.
- Không commit file vào Git hoặc đóng gói vào container image.
- Không sao chép password file vào log, ticket hoặc artifact.
- Luân chuyển credential và thu hồi ngay khi nghi bị lộ.

Ví dụ quyền file trên Linux:

~~~bash
chown jvm:jvm /run/secrets/jmxremote.password
chmod 600 /run/secrets/jmxremote.password
stat -c '%U %G %a %n' /run/secrets/jmxremote.password
~~~

Access file phân biệt role read-only và read-write. Ví dụ cấu trúc:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

Đây là ví dụ role mapping; credential tương ứng được quản lý trong password file/secret system. Chỉ cấp readwrite nếu người dùng thực sự cần gọi operation thay đổi trạng thái. Không dùng role readwrite cho dashboard chỉ đọc metrics.

### 5.4. Kiểm tra cấu hình có hiệu lực

Sau khi JVM khởi động:
- Kiểm tra process command line và runtime flags.
- Kiểm tra port đang listen và interface bind.
- Thử kết nối từ monitoring network hợp lệ.
- Xác nhận kết nối không credential bị từ chối.
- Xác nhận role read-only không gọi được write operation.
- Xác nhận certificate validation hoạt động.
- Kiểm tra firewall/security group chỉ cho phép source cần thiết.
- Kiểm tra log không in password hoặc secret.

Không chỉ dựa vào file config. Một launcher hoặc environment override có thể khiến JVM dùng cấu hình khác.

## 6. Giới hạn network cho JMX/RMI

### 6.1. Chỉ mở management plane cần thiết

Remote JMX nên nằm trong management network riêng. Giới hạn nguồn bằng firewall, security group, Kubernetes NetworkPolicy hoặc cơ chế tương đương.

Không expose JMX trực tiếp ra Internet. Không mở port rộng cho toàn bộ subnet nếu chỉ một monitoring collector cần truy cập.

### 6.2. Cố định RMI server port

RMI có thể dùng port động nếu không cấu hình rõ. Điều này gây khó cho firewall và có thể vô tình mở thêm listener.

Cấu hình registry port và RMI server port cố định theo khả năng JDK, sau đó xác minh port thực tế bằng công cụ OS/network. Đảm bảo cả hai port chỉ reachable từ management clients.

### 6.3. VPN, bastion hoặc proxy

Nếu operator cần truy cập JMX từ xa, ưu tiên đường truy cập qua VPN/bastion hoặc management gateway có authentication và audit. Không mở connector cho workstation bất kỳ.

Gateway không thay thế TLS hoặc JMX authorization. Nó chỉ là một lớp kiểm soát bổ sung.

### 6.4. Kubernetes và container

Trong Kubernetes:
- Không publish JMX port qua public Ingress.
- Dùng internal Service hoặc port-forward có kiểm soát khi cần.
- NetworkPolicy giới hạn pod/source có thể truy cập.
- Secret mount chỉ vào container cần dùng.
- Không ghi password vào ConfigMap.
- Kiểm tra process chạy đúng UID/GID và file permission.
- Audit ai có quyền exec/port-forward vào pod.

Quyền exec vào container có thể cho phép đọc environment, mounted secret hoặc attach JVM. Vì vậy RBAC cho exec/port-forward cũng là một phần bảo vệ JMX.

## 7. JMX local access và attach mechanism

### 7.1. Không phải chỉ remote mới có rủi ro

Người có quyền OS user phù hợp có thể attach vào JVM hoặc đọc file process, tùy JDK/OS/policy. Attach có thể cho phép lấy thread dump, heap dump, JFR hoặc truy vấn runtime.

Bảo vệ local access bằng:
- Chạy mỗi service dưới OS identity riêng.
- Giới hạn quyền shell/exec vào host và container.
- Bảo vệ /proc, process namespace và diagnostic directories.
- Giới hạn quyền đọc JVM command line/environment.
- Theo dõi hành động attach và administrative command nếu platform hỗ trợ.

### 7.2. DisableAttachMechanism

HotSpot có flag:

~~~bash
-XX:+DisableAttachMechanism
~~~

Flag này có thể vô hiệu hóa attach mechanism. Tuy nhiên, nó cũng có thể ngăn công cụ vận hành hợp lệ như jcmd hoặc profiler attach hoạt động. Chỉ bật khi mô hình vận hành đã có đường chẩn đoán thay thế và đã thử nghiệm.

Không xem flag này là biện pháp bảo vệ duy nhất. OS account, container exec, debugger permission và file access vẫn cần được kiểm soát.

### 7.3. Local-only monitoring

Nếu chỉ cần metrics nội bộ, cân nhắc dùng local JMX hoặc metrics exporter có authentication phù hợp và không mở remote management connector. Chỉ expose các metric cần thiết, không export system properties hoặc MBean operation nhạy cảm.

## 8. Bảo vệ heap dump và core dump

### 8.1. Vì sao dump đặc biệt nhạy cảm?

Heap dump có thể chứa:
- Token, password, API key, cookie và session object.
- Private key hoặc cryptographic material nếu ứng dụng giữ trong heap.
- Request/response payload, email, số điện thoại và dữ liệu cá nhân.
- SQL, query, cache entry và dữ liệu nghiệp vụ.
- Object của thư viện bên thứ ba.

Core dump có thể chứa gần như toàn bộ memory process, gồm cả native buffer và dữ liệu tạm. Coi core dump là artifact có độ nhạy cảm rất cao.

### 8.2. Đường dẫn dump riêng

Cấu hình heap dump vào thư mục hạn chế quyền:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/jvm-dumps
~~~

Tạo thư mục với owner và permission phù hợp trước khi chạy JVM. Không đặt dump vào web root, shared temp folder hoặc workspace mà nhiều user có thể đọc.

Core dump cần tuân thủ core limit, coredump handler và policy của host. Nếu dùng systemd-coredump hoặc container runtime, xác định nơi artifact thực tế được lưu và ai có quyền truy xuất.

### 8.3. Đánh giá dung lượng và tác động

Heap/core dump có thể rất lớn và làm đầy disk. Trước khi tạo:
- Kiểm tra free space và quota.
- Ước lượng kích thước theo heap/process footprint.
- Chọn volume riêng có capacity phù hợp.
- Theo dõi I/O và tác động latency.
- Đặt giới hạn số dump đồng thời.
- Xác định cleanup/retention tự động.

Không dump toàn bộ process cho mọi incident. Chọn thread dump, JFR hoặc metrics trước nếu câu hỏi điều tra không cần object/native memory đầy đủ.

### 8.4. Mã hóa khi lưu và truyền

Lưu dump trong encrypted volume/object storage với encryption-at-rest. Khi chuyển cho chuyên gia phân tích, dùng kênh truyền được mã hóa và quyền truy cập tạm thời.

Nếu công cụ phân tích cần file plaintext, chỉ giải mã trong workspace điều tra được bảo vệ; không tạo thêm bản sao không kiểm soát. Giữ checksum để phát hiện thay đổi khi chuyển file.

### 8.5. Chia sẻ có kiểm soát

Trước khi chia sẻ:
- Xác định người nhận và mục đích.
- Cấp quyền đúng incident, có thời hạn.
- Không đính kèm dump vào issue/ticket công khai.
- Không tải lên dịch vụ phân tích bên ngoài nếu chưa được phê duyệt.
- Ghi lại ai tải, khi nào và từ đâu.
- Thu hồi link/token sau khi hoàn tất.

Redaction trên heap/core dump không đơn giản như xóa một dòng log. Nếu cần chia sẻ, ưu tiên tạo bản trích xuất đã được kiểm tra hoặc môi trường phân tích có kiểm soát.

## 9. Bảo vệ thread dump, JFR và GC log

### 9.1. Thread dump

Thread dump thường nhỏ hơn heap dump nhưng vẫn có thể tiết lộ:
- Tên thread và component.
- Tên class/method và call path.
- Host, path hoặc endpoint xuất hiện trong stack.
- Lock topology và hoạt động nội bộ.
- Một số message/context nếu framework đưa dữ liệu vào thread name hoặc exception.

Lưu thread dump vào incident storage hạn chế quyền. Redact thông tin nhạy cảm trước khi trích đoạn vào ticket. Giữ bản gốc trong nơi bảo vệ nếu cần điều tra.

### 9.2. Java Flight Recorder

JFR có thể chứa stack trace, exception message, thread name, class, allocation sample, socket/file I/O metadata và custom application event. Event được bật và mức chi tiết phụ thuộc recording settings.

Không bật custom event ghi toàn bộ request payload hoặc secret. Dùng threshold, duration và event set tối thiểu đủ trả lời câu hỏi. Lưu recording cùng metadata JDK/settings/timestamp và kiểm soát quyền tải.

Ví dụ recording ngắn:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure/jfr/incident.jfr
~~~

Profile settings có overhead và coverage phụ thuộc JDK. Kiểm tra event configuration trước khi dùng trong production.

### 9.3. GC log

GC log thường không chứa object payload, nhưng có thể tiết lộ:
- Heap size và memory layout.
- Collector, JVM version và flags.
- Thời điểm traffic/GC cycle.
- File path, host hoặc process metadata nếu cấu hình logging đưa vào.
- Thông tin hữu ích để suy ra tải và capacity.

Đặt log directory có quyền ghi/đọc hạn chế, rotation và retention. Tránh ghi log vào thư mục dùng chung hoặc endpoint public.

### 9.4. Application log và exception

Không ghi access token, password, Authorization header, session cookie, private key hoặc toàn bộ payload vào exception/log. Dùng structured logging với field allowlist và redaction ở điểm ghi.

Nếu cần correlation, dùng request ID hoặc pseudonymous identifier thay vì secret gốc. Không giả định logger tự che mọi field.

## 10. Bí mật trong JVM command line và system properties

### 10.1. Tránh truyền secret bằng -D

Một số ứng dụng truyền password qua system property:

~~~bash
java -Ddb.password=secret-value -jar app.jar
~~~

Cách này có thể làm lộ secret qua:
- Process listing và command-line inspection.
- JVM diagnostic output hoặc system properties.
- Script launcher, shell history và deployment metadata.
- Crash/diagnostic artifact.

Không dùng secret thật trong ví dụ hoặc production command line. Dùng secret reference hoặc file path được bảo vệ, rồi để ứng dụng đọc secret tại runtime.

### 10.2. System properties vẫn có thể bị quan sát

Một số diagnostic command có thể in system properties:

~~~bash
jcmd <pid> VM.system_properties
~~~

Do đó không đặt password, API key hoặc token trong property chỉ vì nó không nằm trong application log. Hạn chế quyền attach và quyền đọc process metadata.

### 10.3. Environment variables cũng cần bảo vệ

Environment variable có thể xuất hiện trong process metadata, /proc/<pid>/environ, crash report hoặc diagnostic tooling tùy OS/quyền. Chúng tiện cho injection nhưng không tự động là secret store.

Nếu dùng environment:
- Giới hạn ai được inspect process/container.
- Không dump environment vào log.
- Ưu tiên secret volume hoặc secret manager khi nền tảng hỗ trợ.
- Tránh đặt secret trong shell command, CI log hoặc manifest công khai.
- Xoay vòng secret và restart/reload theo lifecycle cần thiết.

### 10.4. Secret file và permission

Nếu ứng dụng đọc secret từ file:
- Mount từ secret manager/platform secret volume.
- Đặt owner/UID/GID đúng.
- Chỉ cấp read cho process cần dùng.
- Không copy vào image layer hoặc repository.
- Không dùng thư mục world-readable.
- Xác minh backup và snapshot cũng được mã hóa.

Ví dụ kiểm tra permission trên Linux:

~~~bash
stat -c '%U %G %a %n' /run/secrets/db-password
namei -l /run/secrets/db-password
~~~

Cần bảo vệ cả thư mục cha; file mode an toàn nhưng parent directory cho phép thay thế file vẫn có rủi ro.

## 11. Quản lý keystore, truststore và certificate

### 11.1. Keystore chứa private key

Keystore có thể chứa private key dùng cho TLS server, client authentication hoặc ký dữ liệu. Bảo vệ file và password riêng biệt.

Không commit keystore/password vào Git hoặc nhúng vào container image. Mount từ secret store, giới hạn quyền đọc và audit việc truy xuất.

### 11.2. Truststore và trust anchors

Truststore chứa certificate hoặc CA được tin cậy. Thay truststore có thể làm ứng dụng tin một endpoint không mong muốn hoặc từ chối endpoint hợp lệ.

Kiểm soát:
- Nguồn phát hành certificate.
- Fingerprint và validity.
- Truststore version.
- Rotation/renewal procedure.
- Quyền ghi và thay thế file.
- Audit khi trust anchor thay đổi.

### 11.3. Không tắt xác thực TLS để xử lý lỗi kết nối

Khi TLS handshake fail, tìm nguyên nhân protocol, cipher, certificate chain, hostname hoặc truststore. Không dùng trust-all manager hoặc tắt hostname verification để làm lỗi biến mất.

Thay đổi trust policy phải được review và kiểm thử với cả certificate hợp lệ lẫn certificate không hợp lệ.

## 12. Secret injection và rotation

### 12.1. Nguồn cấp secret

Các nguồn phổ biến:
- Secret manager của nền tảng.
- Kubernetes Secret với encryption/RBAC phù hợp.
- Secret volume do orchestrator mount.
- OS credential store hoặc protected file.
- Short-lived credential từ identity provider.

Chọn cơ chế theo threat model và platform. Một Kubernetes Secret dạng base64 không tự nó là encryption; phải kiểm tra encryption at rest, RBAC và quyền đọc API.

### 12.2. Không lưu secret trong image hoặc repository

Dockerfile, build argument, environment manifest, Helm values, CI log và source control có thể để lại secret trong layer/history/artifact.

Dùng secret injection ở runtime. Kiểm tra image history, CI logs, rendered manifest và deployment metadata để bảo đảm secret không bị ghi vào artifact build.

### 12.3. Rotation

Quy trình rotation nên có:
1. Tạo credential/certificate mới.
2. Cấp quyền song song trong thời gian chuyển tiếp nếu hệ thống hỗ trợ.
3. Cập nhật secret source.
4. Reload/restart ứng dụng theo cơ chế an toàn.
5. Xác nhận kết nối bằng credential mới.
6. Thu hồi credential cũ.
7. Ghi audit và kiểm tra không còn bản sao cũ.

JVM hoặc thư viện có thể cache secret/certificate trong memory. Xác định có cần reload context hay restart process để thay đổi thực sự có hiệu lực.

### 12.4. Không log secret khi debug cấu hình

Khi debug, chỉ log tên secret reference, version hoặc trạng thái loaded/expired, không log giá trị. Không in toàn bộ environment, system properties hoặc rendered config vào startup log.

## 13. Retention và vòng đời artifact

### 13.1. Đặt thời hạn theo mục đích

Retention phụ thuộc:
- Mức độ nhạy cảm.
- Mục đích điều tra.
- Yêu cầu pháp lý/compliance.
- Thời gian incident review.
- Dung lượng storage.
- Khả năng tái tạo artifact.

Heap/core dump nên có thời hạn ngắn và quyền truy cập nghiêm ngặt. JFR/thread/GC logs có thể giữ lâu hơn nếu đã đánh giá nội dung và được policy cho phép.

Không dùng một thời hạn chung cho mọi loại artifact.

### 13.2. Manifest cho mỗi incident

Ghi:
- Incident ID và service.
- Artifact name/type/size.
- Host/container/PID và application build.
- JDK vendor/version/build.
- Timestamp và timezone.
- Người/công cụ thu thập.
- SHA-256 checksum.
- Classification và access group.
- Storage location và encryption status.
- Expiry/deletion date.
- Redaction hoặc transformation đã thực hiện.

Manifest không chứa secret value. Nó chỉ lưu metadata cần để truy xuất và kiểm toán.

### 13.3. Xóa an toàn và backup

Xóa artifact theo policy và xác nhận các bản sao trong object versioning, backup, replica và local temp cũng hết hạn. Xóa một file trên filesystem không bảo đảm dữ liệu đã biến mất khỏi snapshot hoặc backup.

Nếu storage dùng encryption-at-rest, key lifecycle và key deletion cũng là một phần của quá trình xử lý dữ liệu hết hạn.

## 14. Xử lý khi JMX credential hoặc artifact bị lộ

### 14.1. Credential JMX bị lộ

1. Thu hồi hoặc rotate credential/certificate.
2. Chặn source network đáng ngờ và kiểm tra listener exposure.
3. Xem authentication/audit log nếu có.
4. Kiểm tra MBean operation và thay đổi runtime bất thường.
5. Xác minh không có account/role không mong muốn.
6. Cập nhật secret store và redeploy/reload.
7. Ghi incident timeline và phạm vi ảnh hưởng.

Nếu JMX không có audit chi tiết, ghi rõ khoảng trống và dùng OS/network/application logs để bổ sung.

### 14.2. Dump hoặc recording bị chia sẻ sai

1. Thu hồi link/token và quyền truy cập.
2. Xác định tất cả recipient, download và bản sao đã tạo.
3. Cô lập artifact và đánh giá loại dữ liệu chứa trong đó.
4. Xoay vòng secret có khả năng đã nằm trong memory.
5. Thực hiện quy trình privacy/security incident nếu có dữ liệu cá nhân.
6. Xóa bản sao theo policy và giữ audit evidence cần thiết.
7. Sửa quyền storage, workflow và retention để tránh lặp lại.

Không giả định xóa link là thu hồi được file đã tải xuống. Phải đánh giá bản sao offline và secret có thể bị trích xuất.

### 14.3. Secret xuất hiện trong log hoặc command line

Xoay vòng secret trước nếu có nguy cơ sử dụng được. Sau đó:
- Hạn chế quyền log/diagnostic store.
- Redact hoặc quarantine bản log bị lộ.
- Xem shell history, CI log và process metadata.
- Sửa injection mechanism.
- Xác minh secret mới không bị ghi lại.
- Kiểm tra backup và log aggregation retention.

## 15. Ví dụ cấu hình và vận hành an toàn

### 15.1. Mẫu checklist trước khi bật remote JMX

~~~text
[ ] Chỉ bật khi có use case monitoring/management rõ ràng.
[ ] Chọn registry port và RMI port cố định.
[ ] Bind/quảng bá hostname thuộc management network.
[ ] Bật authentication.
[ ] Bật TLS và xác minh certificate/hostname.
[ ] Tách role readonly và readwrite.
[ ] Password file nằm trong secret volume, quyền đọc tối thiểu.
[ ] Firewall/NetworkPolicy chỉ cho phép collector/operator cần thiết.
[ ] Không expose qua public Ingress.
[ ] Test unauthenticated access bị từ chối.
[ ] Test readonly role không gọi write operation.
[ ] Audit và rotation đã có người phụ trách.
~~~

### 15.2. Mẫu layout thư mục artifact

~~~text
/var/lib/jvm-secure/
  incidents/
    INC-2026-0042/
      manifest.txt
      thread/
      jfr/
      gc/
      heap/
      core/
~~~

Đây là ví dụ layout; mỗi thư mục cần permission, ownership, encryption và retention theo classification. Không để toàn bộ operator có quyền đọc mọi thư mục chỉ vì cùng một root path.

### 15.3. Ví dụ JVM startup không nhúng credential

~~~bash
java \
  -Dapp.config=/etc/my-service/application.yaml \
  -Dapp.secret.file=/run/secrets/my-service \
  -XX:ErrorFile=/var/log/jvm/hs_err_pid%p.log \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/lib/jvm-secure/incidents \
  -jar app.jar
~~~

Trong ví dụ, command line chỉ chứa path tới config/secret file. File được mount với quyền tối thiểu và nội dung được ứng dụng đọc tại runtime. Không ghi giá trị secret trong command line hoặc file cấu hình công khai.

Cần bảo vệ cả path và artifact output: nếu log directory hoặc dump directory cho phép user không liên quan đọc, việc không truyền password qua command line vẫn chưa đủ.

## 16. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách làm tốt hơn |
|---|---|---|
| Mở remote JMX ra mọi interface | Lộ management plane | Bind management network và giới hạn firewall |
| Chỉ bật TLS nhưng không authentication | Client không được nhận diện | Bật authentication và authorization |
| Dùng một role readwrite cho monitoring | Dashboard có quyền thay đổi JVM | Tách readonly/readwrite |
| Đặt password file trong image | Secret tồn tại trong image layer | Mount secret runtime với permission hạn chế |
| Đặt password trong -D | Lộ qua process/diagnostic output | Dùng secret manager hoặc file được bảo vệ |
| Nghĩ environment variable luôn bí mật | Có thể đọc qua process/container metadata | Hạn chế inspect và dùng secret volume phù hợp |
| Lưu heap dump trong shared temp | Người khác đọc được object/credential | Dùng encrypted restricted storage |
| Gửi core dump vào ticket công khai | Lộ gần toàn bộ memory process | Dùng incident storage có audit |
| Bật JFR event quá chi tiết | Ghi exception/payload/path nhạy cảm | Chọn event tối thiểu, duration và threshold |
| Không đặt retention | Dump/log tồn tại vô thời hạn | Expiry, cleanup và kiểm tra backup |
| Chỉ xóa link chia sẻ | File đã tải vẫn còn | Thu hồi quyền, xác định bản sao và xử lý secrets |
| Tắt TLS validation để JMX kết nối được | Mất xác thực server | Sửa certificate/truststore đúng cách |

## 17. Checklist bảo vệ JMX, dump, log và secret

- [ ] Xác định dữ liệu nào là public/internal/confidential/restricted.
- [ ] Liệt kê JMX connector, MBean và client đang sử dụng.
- [ ] Tắt remote JMX khi không cần.
- [ ] Nếu cần remote, bật authentication, TLS và authorization.
- [ ] Cố định RMI ports và giới hạn management network.
- [ ] Tách read-only khỏi read-write.
- [ ] Bảo vệ local attach, shell/exec và process metadata.
- [ ] Lưu heap/core dump trong storage mã hóa, quyền hạn chế.
- [ ] Bảo vệ JFR, thread dump, GC log và application log.
- [ ] Không ghi secret vào command line, system properties, image hoặc repository.
- [ ] Mount secret với owner/permission tối thiểu.
- [ ] Bảo vệ keystore, truststore và private key.
- [ ] Có quy trình rotation và thu hồi credential.
- [ ] Có manifest, checksum, access audit và expiry.
- [ ] Kiểm tra backup/replica/local copy khi xóa artifact.
- [ ] Có incident procedure cho credential hoặc dump bị lộ.

## 18. Ghi nhớ

JMX là management interface, không chỉ là metrics endpoint. Remote JMX cần authentication, TLS, authorization, port cố định và network restriction; role monitoring chỉ nên đọc. Local attach, shell/exec và quyền đọc process cũng có thể mở đường truy cập runtime.

Heap/core dump, JFR, thread dump và log có thể tiết lộ dữ liệu người dùng, topology, token hoặc private key. Lưu chúng trong storage được phân loại, mã hóa, giới hạn quyền, audit và retention. Dump không nên được gửi qua ticket hoặc dịch vụ ngoài nếu chưa được phê duyệt.

Không đặt secret trong JVM command line, system properties, source control, image hoặc log. Dùng secret manager/secret volume, permission tối thiểu, rotation và thu hồi. Khi credential/artifact bị lộ, xử lý cả quyền truy cập lẫn các bản sao đã tải xuống, xoay secret có nguy cơ bị trích xuất và lưu audit evidence.

Một quy trình chẩn đoán an toàn phải bảo đảm người có nhiệm vụ điều tra vẫn lấy được bằng chứng cần thiết, trong khi mỗi giao diện, artifact và secret chỉ được truy cập bởi danh tính được phép, trong thời gian cần thiết và theo mục đích đã xác định.
