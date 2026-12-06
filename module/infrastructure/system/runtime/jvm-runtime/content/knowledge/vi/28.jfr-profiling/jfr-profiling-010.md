# Lưu, chia sẻ và bảo vệ dữ liệu chẩn đoán có thể chứa thông tin nhạy cảm

Dữ liệu chẩn đoán JVM giúp giải thích sự cố và cải thiện hiệu năng, nhưng nhiều artifact có thể chứa thông tin nội bộ hoặc dữ liệu người dùng. JFR recording có thể lưu stack trace, tên thread, đường dẫn file, endpoint và field do ứng dụng tự ghi. Heap dump có thể chứa object đang sống, bao gồm token, session, request payload hoặc dữ liệu cá nhân. Thread dump, GC log, system properties, command line và Native Memory Tracking cũng có thể tiết lộ cấu trúc hệ thống, tên dịch vụ, đường dẫn và cấu hình triển khai.

Vì vậy, file chẩn đoán cần được quản lý như dữ liệu có mức nhạy cảm phù hợp với nội dung thực tế. Trước khi thu thập, hãy xác định câu hỏi cần trả lời và loại artifact tối thiểu cần thiết. Sau khi thu thập, giới hạn người truy cập, mã hóa khi lưu/truyền, ghi nhận nguồn gốc và thời gian, đặt thời hạn lưu, rồi xóa hoặc hủy quyền truy cập khi hết mục đích. Khi cần chia sẻ cho nhóm khác hoặc nhà cung cấp, tạo bản chia sẻ có phạm vi tối thiểu và dùng kênh được phê duyệt.

Bài học này hướng dẫn vòng đời an toàn của dữ liệu chẩn đoán từ lập kế hoạch, thu thập, lưu trữ, chia sẻ, khử định danh đến retention và xử lý sự cố. Trọng tâm là JFR, heap dump, thread dump, GC log và các dữ liệu JVM liên quan.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện loại thông tin nhạy cảm có thể xuất hiện trong các artifact chẩn đoán JVM.
2. Phân biệt mức rủi ro của JFR, heap dump, thread dump, GC log và native/core dump.
3. Áp dụng nguyên tắc thu thập tối thiểu theo câu hỏi chẩn đoán.
4. Bảo vệ file bằng quyền truy cập tối thiểu và mã hóa.
5. Chia sẻ dữ liệu nội bộ hoặc với vendor qua kênh được kiểm soát.
6. Hiểu giới hạn của việc redaction trên file nhị phân như JFR và heap dump.
7. Bảo toàn tính toàn vẹn và nguồn gốc của bằng chứng.
8. Đặt retention, lưu trữ và xóa dữ liệu theo mục đích.
9. Thiết kế custom JFR event tránh ghi payload nhạy cảm.
10. Xử lý an toàn khi artifact bị gửi nhầm hoặc lộ quyền truy cập.
11. Lập checklist và runbook cho quy trình diagnostic data.

## 1. Vì sao dữ liệu chẩn đoán có thể nhạy cảm?

### 1.1. Dữ liệu kỹ thuật vẫn có thể tiết lộ thông tin quan trọng

Một file được tạo ra để debug không tự động là dữ liệu vô hại. Nó có thể tiết lộ:

- Danh tính người dùng, session hoặc request.
- Token, password, API key hoặc credential bị giữ trong heap/configuration.
- Nội dung request/response hoặc dữ liệu nghiệp vụ.
- Tên host, IP, port, URL, database/schema và endpoint nội bộ.
- Đường dẫn filesystem, tên file, tên class/package và cấu trúc repository.
- Tên thread, stack trace, lock và trạng thái runtime.
- Cấu hình JVM, system properties và command line.
- Thông tin về topology, phiên bản phần mềm và thành phần hạ tầng.

Mức nhạy cảm phụ thuộc ứng dụng, event settings, instrumentation và thời điểm thu thập. Không thể phân loại một loại file chỉ dựa vào phần mở rộng.

### 1.2. Dữ liệu gián tiếp cũng có giá trị nhạy cảm

Ngay cả khi không có password rõ ràng, dữ liệu chẩn đoán có thể giúp suy ra cấu trúc nội bộ. Ví dụ:

- Stack trace tiết lộ tên module, framework và code path.
- Thread name chứa tenant, customer hoặc job identifier.
- Socket event chứa địa chỉ peer.
- File I/O event chứa path.
- JFR custom event có thể ghi request ID hoặc business field.
- Heap dump giữ object mà ứng dụng chưa giải phóng.

Thông tin gián tiếp vẫn có thể hữu ích cho người không được phép truy cập hệ thống.

### 1.3. Rủi ro tăng khi chia sẻ

Trong môi trường production, artifact thường được chuyển từ process sang máy phân tích, object storage, ticket hoặc vendor support. Mỗi lần sao chép tạo thêm vị trí cần bảo vệ.

Một file đã được thu thập an toàn vẫn có thể bị lộ khi:

- Đặt trong thư mục chia sẻ công khai.
- Gắn vào ticket có quá nhiều người truy cập.
- Gửi qua kênh không được phê duyệt.
- Upload lên dịch vụ lưu trữ cá nhân.
- Giữ lại vô thời hạn trong máy cá nhân hoặc thư mục tạm.
- Chia sẻ cả heap dump khi chỉ cần một đoạn log đã được lọc.

### 1.4. Xác định mục đích trước khi thu thập

Hãy viết một câu hỏi chẩn đoán cụ thể, ví dụ:

- "GC pause nào overlap với latency spike?"
- "Thread nào đang chờ monitor này?"
- "Object type nào chiếm retained heap lớn?"
- "Allocation sample nào cho thấy churn tăng?"
- "Native memory category nào tăng theo thời gian?"

Câu hỏi quyết định artifact cần thiết. Nếu chỉ cần timeline GC, có thể GC log/JFR cấu hình phù hợp đủ dùng; không cần lấy heap dump chứa toàn bộ object graph.

## 2. Các loại artifact và mức rủi ro

### 2.1. JFR recording

JFR thường chứa event runtime, stack trace, thread metadata, allocation sample, I/O và event ứng dụng tùy settings.

Thông tin có thể nhạy cảm:

- Tên class, method, package và thread.
- File path, socket peer hoặc endpoint nếu event ghi.
- Stack trace thể hiện cấu trúc nội bộ.
- Field trong custom event.
- Correlation ID hoặc operation ID.
- Một số giá trị chuỗi được ứng dụng tự ghi.

JFR không mặc nhiên chứa toàn bộ heap object, nhưng không nên mặc định nó không có dữ liệu nhạy cảm. Hãy xem event configuration và custom instrumentation.

### 2.2. Heap dump

Heap dump có thể chứa phần lớn object graph tại thời điểm dump, bao gồm object đang reachable và các dữ liệu được giữ trong memory.

Rủi ro thường cao vì có thể chứa:

- Password/token trong object cấu hình hoặc client.
- Session, cookie và thông tin xác thực.
- Request/response payload.
- Dữ liệu cá nhân hoặc thông tin thanh toán.
- SQL, query parameter và cache value.
- Key/secret tạm thời còn nằm trong heap.

Heap dump nên được xử lý như dữ liệu có độ nhạy cảm cao trừ khi đã đánh giá cụ thể và có lý do khác.

### 2.3. Thread dump

Thread dump thường chứa tên thread, state, stack trace, monitor/lock và thông tin đồng bộ. Một thread dump Java tiêu chuẩn thường không in toàn bộ local variable, nhưng stack, thread name, lock identity và framework message vẫn có thể tiết lộ cấu trúc hoặc dữ liệu nội bộ.

Một số công cụ mở rộng có thể bổ sung thêm thông tin. Không suy ra mức an toàn từ việc một thread dump thông thường không hiển thị local variable.

### 2.4. GC log

GC log có thể chứa:

- Tên collector và phase.
- Heap size/occupancy.
- Thời gian pause.
- Tên vùng/pool hoặc thông tin runtime.
- Timestamp, uptime và file path.
- Thông tin worker/thread hoặc nguyên nhân collection.

Thông thường GC log ít chứa application payload hơn heap dump, nhưng vẫn có thể tiết lộ phiên bản runtime, cấu hình và topology.

### 2.5. NMT và runtime metadata

Native Memory Tracking, class loader stats, JVM flags và system properties có thể tiết lộ:

- Heap/metaspace/code cache sizing.
- Số lượng thread và cấu trúc class loader.
- Đường dẫn cài đặt hoặc thư viện.
- Property chứa endpoint hoặc cấu hình dịch vụ.
- Tên agent/profiler và tùy chọn runtime.

Lệnh in command line hoặc system properties cần được rà soát vì credential đôi khi bị truyền nhầm qua argument/property.

### 2.6. Native/core dump

Core dump hoặc process dump có thể chứa memory của process ở mức rất rộng, bao gồm cả heap, native allocation, buffer và dữ liệu tạm. Đây thường là artifact có rủi ro cao và kích thước lớn.

Chỉ thu thập khi cần thiết, có quyền phù hợp, dung lượng lưu trữ và kế hoạch xử lý rõ ràng.

### 2.7. Bảng phân loại ban đầu

| Artifact | Nội dung điển hình | Cách xử lý mặc định |
|---|---|---|
| JFR | Runtime events, stack, thread, custom fields | Hạn chế truy cập; rà soát settings và custom event |
| Heap dump | Object graph và dữ liệu trong heap | Xử lý như dữ liệu nhạy cảm cao |
| Thread dump | Thread name/state, stack, lock | Hạn chế chia sẻ; lọc thông tin nội bộ khi tạo bản chia sẻ |
| GC log | Collection, pause, heap và runtime metadata | Bảo vệ theo cấu hình và nội dung thực tế |
| NMT/JVM flags | Native memory categories, flags, properties | Rà soát path, endpoint và credential |
| Core/native dump | Memory process và native state | Bảo vệ nghiêm ngặt, phạm vi người nhận rất hẹp |

Bảng là phân loại khởi đầu. Chính sách dữ liệu của tổ chức và nội dung thực tế quyết định mức bảo vệ cuối cùng.

## 3. Nguyên tắc thu thập tối thiểu

### 3.1. Chọn artifact nhỏ nhất có thể trả lời câu hỏi

| Câu hỏi | Artifact nên cân nhắc trước |
|---|---|
| Pause GC có trùng latency spike? | GC log hoặc JFR với GC/safepoint events |
| CPU hotspot ở đâu? | JFR execution sampling |
| Thread nào bị block? | Thread dump và JFR lock/park events |
| Class nào giữ nhiều heap? | Class histogram trước; heap dump khi cần retention path |
| Object nào giữ reference? | Heap dump có kiểm soát |
| RSS tăng nhưng heap ổn định? | NMT và OS/container metrics |
| Request nào chậm? | Metrics/trace, custom JFR event nếu cần |

Không thu thập heap dump mặc định khi một thread dump hoặc JFR recording có thể trả lời câu hỏi.

### 3.2. Giới hạn thời lượng và phạm vi

Đối với JFR:

- Chọn settings phù hợp, tránh bật mọi event.
- Đặt duration hoặc retention.
- Chỉ bật event detail cần thiết.
- Giới hạn số recording đồng thời.
- Dump snapshot tại thời điểm có lý do.

Đối với thread dump, thu một số snapshot có chủ đích thay vì dump liên tục. Với heap dump, chọn thời điểm và process phù hợp, tránh tạo nhiều bản sao không cần thiết.

### 3.3. Hạn chế dữ liệu trong custom event

Custom JFR event nên ghi field phục vụ chẩn đoán, ví dụ:

- Operation name.
- Outcome/status class.
- Duration.
- Size bucket.
- Một correlation ID đã được phép và có thời hạn sử dụng.

Không ghi request body, password, access token, cookie, full SQL parameter hoặc dữ liệu người dùng nếu không thực sự cần.

### 3.4. Không đưa secret vào command line

Các lệnh chẩn đoán có thể in command line hoặc system properties. Vì vậy, tránh truyền credential qua:

- JVM argument.
- Property dạng `-D`.
- Environment variable nếu process dump/diagnostic có thể truy cập.
- Filename hoặc recording name.
- Script argument được log lại.

Dùng secret manager hoặc cơ chế credential phù hợp của nền tảng. Nếu secret đã xuất hiện trong artifact, xem nó như đã bị lộ tới những người có thể đọc artifact và xử lý theo quy trình credential exposure.

### 3.5. Thu thập đúng process và đúng khoảng thời gian

Ghi lại:

- Service/instance.
- PID và container/namespace.
- JDK vendor/version.
- Timestamp bắt đầu/kết thúc.
- Command và settings.
- Người hoặc automation thực hiện.
- Lý do thu thập.

Điều này giúp không nhầm artifact của instance khác và có thể tái dựng nguồn gốc dữ liệu.

## 4. Bảo vệ file ngay sau khi tạo

### 4.1. Thư mục riêng cho diagnostic data

Lưu artifact trong thư mục được chỉ định, có quyền truy cập giới hạn. Tránh thư mục web root, thư mục chia sẻ mặc định, home directory dùng chung hoặc thư mục tạm không có retention policy.

Tên file nên mang tính vận hành, ví dụ:

~~~text
service-a_instance-03_jfr_2026-12-05T1015Z.jfr
service-a_instance-03_threads_2026-12-05T1015Z.txt
~~~

Không đặt tên file chứa user name, email, token, session ID hoặc nội dung request.

### 4.2. Quyền truy cập tối thiểu

Chỉ cấp quyền cho người cần phân tích artifact. Tách quyền:

- Tạo artifact.
- Đọc/phân tích.
- Chia sẻ/chuyển giao.
- Xóa hoặc thay đổi retention.

Không cấp quyền rộng cho toàn bộ nhóm chỉ vì việc điều tra cần một vài người.

### 4.3. Ví dụ quyền file trên Linux

Có thể tạo thư mục riêng và giới hạn quyền:

~~~bash
install -d -m 0700 /var/lib/app-diagnostics
chmod 0600 /var/lib/app-diagnostics/incident.jfr
ls -ld /var/lib/app-diagnostics
ls -l /var/lib/app-diagnostics/incident.jfr
~~~

Các mode này là ví dụ cho một user sở hữu file. Trong môi trường thực tế, owner/group và policy của service account cần được cấu hình phù hợp. Quyền Unix không thay thế mã hóa hoặc kiểm soát truy cập ở tầng storage.

### 4.4. Ví dụ ACL trên Windows

Có thể dùng ACL để giới hạn quyền đọc/ghi cho account được chỉ định:

~~~powershell
New-Item -ItemType Directory -Path C:\ProgramData\AppDiagnostics -Force
icacls C:\ProgramData\AppDiagnostics /inheritance:r
icacls C:\ProgramData\AppDiagnostics /grant "DOMAIN\svc-app:(OI)(CI)F"
icacls C:\ProgramData\AppDiagnostics
~~~

Tên account và quyền cần thay theo môi trường. Kiểm tra ACL hiệu lực, quyền của administrator/service account và kế thừa từ thư mục cha. Không copy nguyên ví dụ vào production nếu chưa xác định owner và nhóm được phép truy cập.

### 4.5. Mã hóa khi lưu

Ưu tiên storage có encryption at rest được quản lý tập trung. Với file cần chuyển ra khỏi storage đó, có thể mã hóa bằng công cụ được tổ chức phê duyệt.

Quản lý khóa phải tách khỏi file:

- Không đặt password cạnh file được mã hóa.
- Không truyền key qua cùng kênh với artifact.
- Giới hạn người có quyền giải mã.
- Có quy trình rotate/revoke key.
- Ghi nhận key identity hoặc encryption context cần cho audit, không ghi secret key vào metadata.

### 4.6. Mã hóa khi truyền

Dùng kênh truyền có xác thực và mã hóa, chẳng hạn secure file transfer hoặc portal hỗ trợ bởi tổ chức. Kiểm tra người nhận và quyền truy cập trước khi upload.

Không gửi heap dump/JFR qua kênh chat hoặc email không được phép chỉ vì file cần được chuyển nhanh. Nếu kênh chia sẻ tạo link, kiểm tra phạm vi link, expiration và quyền download.

## 5. Bảo toàn tính toàn vẹn và nguồn gốc

### 5.1. Giữ bản gốc

Khi artifact là bằng chứng điều tra, giữ bản gốc bất biến trong vùng lưu trữ hạn chế. Tạo bản làm việc hoặc bản đã khử định danh riêng.

Không chỉnh sửa file gốc để xóa thông tin rồi tiếp tục gọi đó là bản nguyên gốc.

### 5.2. Tạo checksum

Hash giúp kiểm tra file có thay đổi trong quá trình sao chép hay không. Ví dụ:

~~~bash
sha256sum incident.jfr
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath C:\ProgramData\AppDiagnostics\incident.jfr
~~~

Lưu hash cùng metadata của artifact. Hash không mã hóa file và không chứng minh file an toàn; nó chỉ hỗ trợ kiểm tra tính toàn vẹn khi so sánh với hash đáng tin cậy.

### 5.3. Metadata cần lưu

Ghi lại:

- Artifact ID hoặc tên file.
- Service/instance và PID.
- JDK vendor/version/build.
- Loại artifact và command/settings.
- Thời điểm thu thập, timezone và duration.
- Người/automation tạo file.
- Kích thước và SHA-256.
- Vị trí lưu và phân loại dữ liệu.
- Người nhận, thời điểm chia sẻ và mục đích.
- Retention deadline và trạng thái xóa.

Không ghi nội dung secret vào metadata.

### 5.4. Chain of custody

Với điều tra sự cố quan trọng, cần biết ai đã tạo, đọc, sao chép, chuyển và xóa artifact. Ghi nhận các hành động quan trọng trong hệ thống audit hoặc ticket phù hợp.

Chain of custody không cần biến mọi thao tác thông thường thành thủ tục phức tạp; mục tiêu là có thể giải thích artifact đến từ đâu và đã được xử lý thế nào.

## 6. Khử định danh và tạo bản chia sẻ an toàn

### 6.1. Ưu tiên giảm dữ liệu trước khi ghi

Cách an toàn nhất thường là không ghi dữ liệu nhạy cảm ngay từ đầu:

- Tắt event không cần thiết.
- Không ghi payload.
- Dùng operation type thay cho nội dung request.
- Dùng bucket thay cho giá trị chính xác nếu đủ chẩn đoán.
- Dùng correlation ID đã được policy cho phép.
- Giới hạn recording duration.
- Chọn event threshold hợp lý.

Giảm dữ liệu trước khi tạo thường đáng tin cậy hơn cố xóa dữ liệu khỏi artifact nhị phân sau đó.

### 6.2. Redaction trên JFR

JFR là định dạng nhị phân có cấu trúc. Không dùng tìm-thay chuỗi trên file nhị phân để xóa secret; thao tác đó có thể làm hỏng recording hoặc để sót dữ liệu.

Nếu cần chia sẻ bản đã lọc:

1. Giữ bản gốc trong storage hạn chế.
2. Dùng JMC hoặc công cụ JFR phù hợp để export các event/field cần thiết sang định dạng phân tích.
3. Loại bỏ field không cần thiết, định danh trực tiếp và stack/path nhạy cảm theo yêu cầu.
4. Kiểm tra bản export không còn dữ liệu bị cấm.
5. Ghi rõ đây là bản derivative đã lọc, kèm hash và quy trình tạo.
6. Chỉ chia sẻ bản derivative nếu nó vẫn đủ trả lời câu hỏi.

Export text/CSV có thể làm mất một số quan hệ hoặc metadata của recording; không xem nó là bản JFR gốc tương đương.

### 6.3. Redaction trên heap dump

Heap dump chứa object graph nhị phân. Không nên dùng text editor hoặc script thay byte tùy tiện để xóa password/token. Việc này có thể làm hỏng cấu trúc file, tạo bản không thể phân tích hoặc vẫn để sót bản sao của dữ liệu.

Các lựa chọn an toàn hơn:

- Không chia sẻ heap dump đầy đủ nếu chỉ cần histogram/dominator summary.
- Phân tích trong môi trường kiểm soát và chia sẻ kết quả đã lọc.
- Tạo một reproduction với dữ liệu giả.
- Dùng công cụ chuyên dụng có khả năng xử lý định dạng và kiểm tra output, nếu quy trình được phê duyệt.
- Nếu không thể khử định danh đáng tin cậy, giữ artifact trong vùng hạn chế và cho người phân tích truy cập có kiểm soát.

### 6.4. Redaction trên thread dump và log text

Với text artifact, có thể tạo bản sao rồi lọc:

- Hostname/IP nội bộ nếu không cần.
- User identifier.
- Path chứa tên người dùng.
- Query parameter nhạy cảm.
- Token hoặc credential vô tình xuất hiện.
- Tên thread chứa tenant/customer identifier.

Giữ bản gốc hạn chế và không ghi đè. Sau khi lọc, kiểm tra toàn bộ bản chia sẻ bằng tìm kiếm các pattern nhạy cảm và review thủ công.

### 6.5. Không phá hủy ngữ cảnh chẩn đoán

Redaction quá rộng có thể làm mất stack frame, timestamp, thread identity hoặc event relation cần thiết. Hãy chỉ loại bỏ field nhạy cảm không cần thiết và ghi lại phép biến đổi.

Nếu cần che tên host, có thể thay bằng alias nhất quán như `db-node-1` để vẫn giữ quan hệ giữa các event. Đừng thay mọi giá trị bằng cùng một chuỗi nếu nó làm mất khả năng phân biệt.

### 6.6. Kiểm tra bản chia sẻ trước khi gửi

- Không còn secret, token, cookie hoặc password.
- Không còn payload hay dữ liệu cá nhân ngoài mục đích.
- Đường dẫn/hostname/endpoint được xử lý đúng.
- Trace/correlation ID được phép chia sẻ.
- Timestamp và stack cần thiết vẫn còn.
- File mở được bằng công cụ dự kiến.
- Hash và metadata của bản derivative được ghi.
- Người nhận và kênh đã được xác minh.

## 7. Chia sẻ nội bộ và với vendor

### 7.1. Chia sẻ nội bộ theo nhu cầu công việc

Trước khi chia sẻ, xác định:

- Người nhận có tham gia điều tra không?
- Họ cần artifact gốc hay chỉ cần summary?
- Có thể cung cấp trace ID, GC excerpt hoặc JFR export thay vì heap dump?
- Quyền truy cập sẽ hết hạn khi nào?
- Ai chịu trách nhiệm thu hồi link/quyền?

Dùng nhóm/role có danh sách thành viên được kiểm soát thay vì link công khai.

### 7.2. Chia sẻ cho vendor support

Vendor có thể cần artifact để điều tra lỗi JVM, GC hoặc library. Trước khi upload:

1. Xác nhận case/support request và mục đích.
2. Kiểm tra artifact cụ thể nào được yêu cầu.
3. Xác định dữ liệu nhạy cảm có trong file.
4. Ưu tiên sample hoặc export đã lọc nếu đủ.
5. Dùng portal/kênh upload chính thức được tổ chức chấp thuận.
6. Kiểm tra người/nhóm support có quyền truy cập.
7. Ghi nhận file, hash, thời điểm upload và case reference.
8. Xác định retention/deletion sau khi case đóng.

Không gửi thêm heap dump hoặc core dump chỉ vì vendor yêu cầu "diagnostics" chung chung. Xác nhận nhu cầu và phạm vi trước.

### 7.3. Không gửi credential riêng để mở artifact

Nếu file được mã hóa, chuyển key/password qua kênh độc lập được phê duyệt và chỉ cho đúng người nhận. Không đặt key trong cùng ticket, chat hoặc email với link artifact nếu người có quyền đọc ticket không cần giải mã.

### 7.4. Chia sẻ summary trước

Một summary có thể bao gồm:

- JDK version/vendor.
- Collector và flags liên quan.
- GC pause timeline.
- JFR event summary.
- Thread state counts.
- Heap histogram/dominator top entries đã được lọc.
- Reproduction steps không chứa secret.

Vendor có thể xác định cần thêm artifact nào sau khi xem summary, giảm việc chuyển dữ liệu lớn không cần thiết.

## 8. Retention và xóa dữ liệu

### 8.1. Xác định thời hạn theo mục đích

Không giữ diagnostic artifact vô thời hạn. Thời hạn cần dựa trên:

- Thời gian điều tra.
- Nhu cầu tái hiện hoặc đối chiếu.
- Quy trình incident/audit.
- Yêu cầu của tổ chức và nghĩa vụ lưu trữ áp dụng.
- Mức nhạy cảm và kích thước file.

Ghi retention deadline ngay khi tạo artifact.

### 8.2. Tách artifact đang phân tích và artifact đã hoàn tất

Có thể dùng trạng thái:

- Collected: mới tạo, đang xác minh.
- In analysis: có người chịu trách nhiệm phân tích.
- Shared: đã chuyển cho người nhận cụ thể.
- Archived: cần giữ theo mục đích đã xác định.
- Expired: hết mục đích, chờ xóa.
- Deleted: đã xóa theo quy trình.

Trạng thái nên được theo dõi bằng metadata/ticket hoặc hệ thống lưu trữ, không chỉ bằng tên thư mục.

### 8.3. Xóa bản sao và link chia sẻ

Khi kết thúc:

- Thu hồi quyền và link chia sẻ.
- Xóa bản local/tạm.
- Xóa bản upload không còn cần.
- Kiểm tra bản sao trong ticket, chat hoặc thư mục export.
- Xác nhận retention của backup/object storage.
- Ghi nhận thời điểm và kết quả xóa.

Không giả định xóa file ở một thư mục là đã xóa mọi bản sao.

### 8.4. Giới hạn của secure deletion

Trên SSD, filesystem copy-on-write, snapshot, cloud object storage và backup, ghi đè hoặc xóa file không nhất thiết loại bỏ mọi bản vật lý ngay lập tức.

Dùng cơ chế lifecycle/deletion của storage và encryption key management phù hợp. Với dữ liệu mã hóa, hủy key có thể làm dữ liệu không thể giải mã nếu quy trình key management hỗ trợ; cần hiểu backup/replica của key trước khi dựa vào cách này.

Không hứa rằng một lệnh `rm` hoặc `Remove-Item` bảo đảm secure erase trên mọi thiết bị.

### 8.5. Kiểm tra dung lượng và recording repository

JFR continuous recording có thể dùng disk repository/ring buffer và file dump riêng. Heap/core dump có thể chiếm nhiều dung lượng. Thiết lập quota, retention và cảnh báo disk để diagnostic data không làm đầy filesystem của ứng dụng.

## 9. Xử lý khi artifact bị lộ hoặc gửi nhầm

### 9.1. Nhận diện phạm vi

Khi phát hiện artifact được gửi nhầm hoặc link mở rộng ngoài ý muốn:

1. Xác định file, loại dữ liệu và mức nhạy cảm.
2. Xác định ai đã có quyền hoặc tải file.
3. Ghi lại thời điểm, link, storage và các bản sao đã biết.
4. Thu hồi quyền/link nếu có thể.
5. Bảo toàn audit log cần cho điều tra.

Không xóa vội mọi bằng chứng trước khi ghi nhận phạm vi và thực hiện quy trình incident phù hợp.

### 9.2. Đánh giá credential exposure

Nếu heap dump, command line hoặc system properties có thể chứa token/password:

- Xác định credential cụ thể và hệ thống liên quan.
- Thực hiện rotate/revoke theo quy trình quản lý secret.
- Kiểm tra log/access history.
- Đánh giá session hoặc key cần vô hiệu hóa.
- Không chỉ xóa artifact rồi coi vấn đề đã kết thúc.

Credential đã xuất hiện trong artifact cần được xử lý theo mức độ exposure có thể xảy ra.

### 9.3. Thông báo và ghi nhận

Báo cho owner/security/incident response theo quy trình nội bộ. Ghi nhận artifact, thời gian, người nhận, quyền truy cập, hành động thu hồi và kết quả.

Không chia sẻ rộng thêm file bị lộ trong lúc thông báo; chỉ cung cấp thông tin tối thiểu cần thiết.

## 10. Ví dụ quy trình an toàn với JFR

### 10.1. Chuẩn bị

Xác định mục tiêu: điều tra CPU spike trong 2 phút. Chọn settings phù hợp và output path hạn chế quyền.

Trước khi chạy, khám phá command trên target:

~~~bash
jcmd <pid> help
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.stop
~~~

Chỉ dùng syntax được JVM đích hỗ trợ.

### 10.2. Bắt đầu recording giới hạn thời gian

Ví dụ dạng command thường gặp:

~~~bash
jcmd <pid> JFR.start name=cpu-incident settings=profile duration=2m filename=/var/lib/app-diagnostics/cpu-incident.jfr
~~~

Xác nhận `settings`, `duration` và `filename` bằng help của target. Không đưa user data hoặc secret vào recording name/path.

### 10.3. Kiểm tra trạng thái và file

~~~bash
jcmd <pid> JFR.check
ls -l /var/lib/app-diagnostics/cpu-incident.jfr
sha256sum /var/lib/app-diagnostics/cpu-incident.jfr
jfr summary /var/lib/app-diagnostics/cpu-incident.jfr
~~~

Nếu recording chưa hoàn tất, kiểm tra trạng thái và dùng dump/stop theo help. Không coi file đang được ghi là bản hoàn chỉnh.

### 10.4. Tạo bản chia sẻ

Giữ file gốc trong storage hạn chế. Nếu vendor chỉ cần CPU stack và GC timeline, export event cần thiết bằng công cụ JFR phù hợp, loại bỏ field không cần thiết và review bản export. Ghi hash, settings và quy trình tạo bản derivative.

### 10.5. Kết thúc vòng đời

Sau khi phân tích:

- Thu hồi quyền chia sẻ.
- Xóa bản derivative và bản tạm khi hết mục đích.
- Giữ bản gốc chỉ theo retention đã định.
- Ghi lại trạng thái xóa/archive.
- Kiểm tra disk usage và repository.

## 11. Ví dụ quy trình với heap dump

### 11.1. Đánh giá có thật sự cần heap dump

Nếu câu hỏi chỉ là "heap used tăng hay không", bắt đầu bằng GC log, JMX, histogram hoặc JFR. Heap dump cần thiết khi phải tìm object graph, dominator hoặc path to GC roots.

### 11.2. Chuẩn bị môi trường

Trước khi tạo dump:

- Xác nhận đúng PID.
- Đánh giá impact/pause.
- Ước lượng kích thước file và disk headroom.
- Chọn storage hạn chế quyền và mã hóa.
- Xác định người được phép phân tích.
- Ghi thời điểm và mục đích.
- Đảm bảo file không tự động upload vào backup/chia sẻ rộng ngoài policy.

### 11.3. Phân tích trong môi trường kiểm soát

Nếu có thể, đưa heap dump vào môi trường phân tích cách ly với quyền truy cập hẹp. Không mở file trong máy cá nhân dùng chung hoặc công cụ upload cloud không được phê duyệt.

Chia sẻ kết quả đã lọc như top dominators, class histogram hoặc path summary khi người nhận không cần toàn bộ heap dump.

### 11.4. Kết thúc

Ghi hash và metadata; sau khi phân tích xong, thu hồi quyền và xóa các bản sao theo retention. Nếu phát hiện secret trong heap, đánh giá rotate/revoke thay vì chỉ redaction file.

## 12. Thiết kế custom JFR event an toàn

### 12.1. Chọn field có ích

Ví dụ event chỉ ghi operation và outcome:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.RequestOperation")
@Label("Request operation")
@Category({"Application", "Request"})
public final class RequestOperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;

    @Label("Payload size bucket")
    public String payloadSizeBucket;
}
~~~

Các field trên hỗ trợ phân tích theo operation, kết quả và bucket kích thước mà không cần ghi request body.

### 12.2. Tránh ghi trực tiếp payload

Không nên thêm các field như:

~~~java
public String authorizationHeader;
public String sessionCookie;
public String requestBody;
public String password;
~~~

Đây là ví dụ các field không nên đưa vào custom event thông thường. Nếu có nhu cầu đặc biệt cần dữ liệu chi tiết, phải có mục đích, kiểm soát và quy trình được phê duyệt riêng.

### 12.3. Correlation ID

Correlation ID có thể giúp nối JFR với trace, nhưng có thể làm tăng cardinality và cho phép liên kết tới người dùng/request. Chỉ ghi khi cần, dùng ID đã được policy cho phép, và giới hạn người có thể truy cập file.

Nếu chỉ cần nhóm theo operation, route template hoặc workload class, ưu tiên dimension có cardinality thấp.

### 12.4. Review instrumentation

Trước khi phát hành custom event:

- Review tên và kiểu field.
- Xác định dữ liệu có thể nhạy cảm.
- Kiểm tra mọi code path.
- Xác định event threshold/throttle.
- Đo event volume và overhead.
- Xác định retention của recording.
- Có test kiểm tra không ghi payload/secret.

## 13. Lưu trữ và chia sẻ theo cấp độ

### 13.1. Khu vực lưu trữ

Một thiết kế có thể tách:

- Khu vực thu thập tạm với quyền ghi của service account.
- Khu vực phân tích hạn chế cho nhóm điều tra.
- Khu vực chia sẻ derivative đã review.
- Khu vực archive theo retention.
- Khu vực quarantine cho artifact bị nghi lộ dữ liệu.

Tách vùng giúp kiểm soát ai có thể đọc bản gốc và bản đã lọc.

### 13.2. Phân quyền theo vai trò

| Vai trò | Quyền thường cần |
|---|---|
| Service operator | Tạo artifact và xem trạng thái |
| Incident investigator | Đọc artifact của incident được giao |
| Specialist/vendor | Đọc bản được chia sẻ trong phạm vi case |
| Data/security owner | Review sensitivity và chia sẻ |
| Storage administrator | Quản trị storage theo nhiệm vụ, có audit |
| Retention automation | Archive/xóa theo policy đã cấu hình |

Vai trò cụ thể phụ thuộc tổ chức. Không cấp quyền mặc định chỉ vì người dùng thuộc cùng team kỹ thuật.

### 13.3. Link có thời hạn

Nếu dùng link chia sẻ, ưu tiên:

- Xác thực người nhận.
- Chỉ định danh sách người nhận.
- Hạn download/expiration.
- Có audit access.
- Có thể revoke.
- Không bật public access hoặc anonymous link.

### 13.4. Không dùng kênh cá nhân

Không đưa diagnostic data vào personal cloud, tài khoản lưu trữ riêng hoặc thiết bị không được quản lý. Nếu cần làm việc từ xa, dùng thiết bị và môi trường phân tích được tổ chức cho phép.

## 14. Checklist vòng đời diagnostic data

### Trước khi thu thập

- [ ] Câu hỏi chẩn đoán và mục đích đã rõ.
- [ ] Artifact tối thiểu đã được chọn.
- [ ] Đã xem xét loại dữ liệu có thể xuất hiện.
- [ ] JFR settings/event và duration đã được xác định.
- [ ] Heap/core dump chỉ được chọn khi cần object/process memory.
- [ ] Output path có quyền truy cập và dung lượng phù hợp.
- [ ] Người chịu trách nhiệm và retention deadline đã rõ.

### Khi lưu

- [ ] Artifact nằm trong storage được quản lý.
- [ ] Quyền truy cập theo least privilege.
- [ ] Encryption at rest được áp dụng theo policy.
- [ ] File có timestamp, owner, source và metadata.
- [ ] Hash được lưu nếu cần kiểm tra integrity.
- [ ] Không có secret trong filename/command metadata.

### Khi chia sẻ

- [ ] Người nhận và mục đích đã được xác minh.
- [ ] Chỉ chia sẻ artifact/field cần thiết.
- [ ] Bản gốc được giữ trong vùng hạn chế.
- [ ] Bản derivative đã được review/redact.
- [ ] Kênh truyền được mã hóa và xác thực.
- [ ] Link có scope/expiration và có thể revoke.
- [ ] Hash và lịch sử chuyển giao được ghi nhận.

### Khi kết thúc

- [ ] Recording đã stop và file hoàn chỉnh được xác minh.
- [ ] Quyền chia sẻ đã được thu hồi khi hết mục đích.
- [ ] Bản sao tạm/derivative được xử lý theo retention.
- [ ] Backup/object storage retention được xem xét.
- [ ] Secret exposure được xử lý nếu phát hiện.
- [ ] Audit trail ghi nhận archive/xóa.

## 15. Những nhầm lẫn cần tránh

1. **Cho rằng file diagnostic chỉ chứa dữ liệu kỹ thuật.** Nó có thể chứa identifier, endpoint, payload hoặc credential.
2. **Cho rằng JFR không nhạy cảm vì không phải heap dump.** Stack, thread, I/O và custom event vẫn có thể tiết lộ dữ liệu.
3. **Cho rằng heap dump chỉ chứa object metadata.** Nó có thể chứa giá trị object và secret trong memory.
4. **Cho rằng thread dump luôn không chứa thông tin nhạy cảm.** Thread name, stack, lock và message có thể tiết lộ nội bộ.
5. **Cho rằng GC log luôn an toàn để công khai.** Log có thể tiết lộ cấu hình, version, path và runtime topology.
6. **Cho rằng command line/system properties không chứa credential.** Secret có thể bị truyền nhầm qua argument hoặc property.
7. **Cho rằng thu thập càng nhiều càng tốt.** Artifact lớn làm tăng overhead, storage và exposure surface.
8. **Cho rằng có thể redaction JFR bằng text replace.** JFR là định dạng nhị phân có cấu trúc; cần export/filter bằng công cụ phù hợp.
9. **Cho rằng có thể sửa byte heap dump để xóa password.** Cách đó có thể làm hỏng file và không bảo đảm xóa mọi bản sao.
10. **Cho rằng hash bảo vệ tính bí mật.** Hash chỉ hỗ trợ kiểm tra integrity, không mã hóa.
11. **Cho rằng chmod/ACL thay thế encryption.** Quyền file không bảo vệ dữ liệu khi storage/backup bị truy cập ngoài phạm vi.
12. **Cho rằng xóa file bằng rm bảo đảm secure erase.** Snapshot, backup, SSD và object storage có vòng đời riêng.
13. **Cho rằng link chia sẻ nội bộ luôn an toàn.** Cần kiểm tra audience, expiration và quyền download.
14. **Cho rằng vendor cần toàn bộ heap dump.** Hãy xác nhận câu hỏi và ưu tiên summary/derivative nếu đủ.
15. **Cho rằng redaction càng nhiều càng tốt.** Có thể làm mất timestamp, stack và quan hệ cần cho chẩn đoán.
16. **Cho rằng bản derivative là bản gốc.** Giữ nguồn gốc, hash và lịch sử biến đổi.
17. **Cho rằng recording đã stop thì file chắc chắn hợp lệ.** Phải kiểm tra file tồn tại, kích thước và khả năng đọc.
18. **Cho rằng retention chỉ áp dụng cho file chính.** Cần xét snapshot, copy, export, ticket attachment và backup.
19. **Cho rằng rotate secret là không cần nếu đã xóa artifact.** Nếu credential có thể đã bị đọc, cần đánh giá exposure và thu hồi.
20. **Cho rằng chỉ người tạo file mới chịu trách nhiệm bảo vệ.** Mọi người nhận, sao chép và phân tích đều phải tuân thủ quy trình.

## Kết luận

JFR, heap dump, thread dump, GC log và dữ liệu runtime đều có thể tiết lộ thông tin nhạy cảm ở mức khác nhau. Hãy xác định câu hỏi trước, thu thập artifact tối thiểu, không ghi secret/payload không cần thiết và xử lý heap/core dump với mức bảo vệ cao. Sau khi tạo file, giới hạn quyền truy cập, mã hóa khi lưu/truyền, ghi metadata/hash và bảo toàn bản gốc.

Khi chia sẻ, xác minh người nhận và mục đích, ưu tiên summary hoặc bản derivative đã review, dùng kênh được kiểm soát và ghi lại lịch sử chuyển giao. Không sửa trực tiếp file nhị phân bằng text replace; việc redaction phải dùng công cụ phù hợp và kiểm tra kết quả. Đặt retention deadline, thu hồi link/quyền và xử lý cả các bản sao/backup khi hết mục đích.

Một quy trình diagnostic data tốt phải giúp nhóm kỹ thuật có đủ bằng chứng để giải thích JVM mà vẫn giữ được tính bí mật, toàn vẹn và khả năng truy xuất nguồn gốc của artifact.
