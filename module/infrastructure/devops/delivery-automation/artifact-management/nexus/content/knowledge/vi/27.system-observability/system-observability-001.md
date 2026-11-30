# Đọc nhật ký ứng dụng, truy cập và kiểm toán theo khả năng hỗ trợ

## Mục tiêu bài học

Nexus Repository là điểm trung tâm trong luồng build và phát hành. Khi developer không tải được dependency, pipeline bị 403, repository proxy trả 502, cleanup task xóa nhầm component hoặc tài khoản có quyền publish bất thường, đội vận hành cần biết **request nào đã xảy ra, ai thực hiện, Nexus xử lý ra sao và thay đổi nào đã được ghi nhận**.

Nexus tạo nhiều loại log với mục đích khác nhau. Application log giải thích hoạt động bên trong ứng dụng; request log ghi request HTTP đi vào; outbound request log theo dõi kết nối Nexus gọi ra upstream; task log cô lập output của từng task; audit log ghi các sự kiện thay đổi cấu hình, bảo mật và nội dung repository. Đọc đúng log và ghép chúng theo thời gian, node, user, endpoint và request context giúp khoanh vùng sự cố mà không phải bật DEBUG toàn hệ thống.

Bài thuộc chương **Quan sát hệ thống** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối artifact trong build/release. Sau bài học, bạn có thể:

- Phân biệt application log, request log, outbound-request.log, task log và audit log.
- Xác định vị trí log trong data directory và hiểu cơ chế rotate/compress/retention.
- Đọc request log để truy vết client IP, user, endpoint, status, bytes và latency.
- Đọc nexus.log để tìm startup, warning, exception, repository và storage failures.
- Dùng outbound-request.log để điều tra proxy/upstream, redirect, timeout và response.
- Tìm task execution log và audit event theo thời điểm.
- Hiểu audit capability, JSON line format, event domains và giới hạn của audit logging.
- Cấu hình logger an toàn, dùng INFO/WARN/DEBUG đúng mục đích và tránh bỏ lỡ audit.
- Tìm log trong HA/Kubernetes nơi từng node có log riêng.
- Phân biệt Self-Hosted với Log Management API của Nexus Repository Cloud.
- Bảo vệ log khỏi lộ token, password, thông tin cá nhân và dữ liệu nhạy cảm.
- Xây quy trình điều tra 401/403/5xx, cleanup, repository changes và nghi vấn security incident.

> **Phạm vi:** Nexus Repository 3.x Self-Hosted/HA và một số khác biệt với Nexus Repository Cloud. Log path, request-log implementation, retention, UI, REST API và permission tùy phiên bản/edition/deployment. Tài liệu Sonatype hiện hành mô tả log ở data directory; với HA, Log Viewer không có trong UI và cần thu thập log riêng từng node. Không giả định cấu hình logging của một bản Nexus áp dụng nguyên vẹn cho mọi version.

## 1. Vì sao cần nhiều loại log?

Mỗi loại log trả lời một câu hỏi khác nhau:

| Log | Câu hỏi chính | Ví dụ sử dụng |
|---|---|---|
| **nexus.log** | Ứng dụng đang hoạt động thế nào? | Startup, shutdown, exception, lỗi database/blob store |
| **request.log** | Client nào gọi endpoint nào và nhận kết quả gì? | Maven GET 403, npm tải chậm, client IP/user |
| **outbound-request.log** | Nexus gọi remote/upstream ra sao? | Proxy 407/502, redirect, timeout, remote latency |
| **audit.log** | Ai hoặc process nào thay đổi trạng thái Nexus? | User/role/repository/policy thay đổi, component add/delete |
| **tasks/*.log** | Một task cụ thể đã làm gì? | Cleanup, compact blob store, maintenance |
| **jvm.log** | JVM stdout/stderr hoặc thread dump cho biết gì? | JVM startup output, dump khi điều tra deadlock/performance |

Không log nào tự nó cung cấp toàn bộ câu trả lời. Ví dụ request.log cho thấy request trả 403 nhưng không nhất thiết giải thích privilege nào thiếu. Audit log có thể cho thấy role vừa thay đổi, còn nexus.log/authorization diagnostics mới giúp giải thích lỗi runtime. Cần ghép bằng timestamp, username, IP, URI, node ID và task execution.

## 2. Vị trí log và cách truy cập

### 2.1. Data directory

Theo Sonatype, log files của Nexus Repository nằm trong thư mục:

~~~text
$data-dir/log/
~~~

Data directory có thể được đổi khi cài đặt, chạy container hoặc triển khai Kubernetes. Không hardcode đường dẫn mặc định vào runbook nếu instance đã mount volume khác.

Ví dụ bố cục thường gặp:

~~~text
nexus-data/
  log/
    nexus.log
    nexus-2026-11-29.log.gz
    request.log
    request-2026-11-29.log.gz
    outbound-request.log
    outbound-request-2026-11-29.log.gz
    jvm.log
    audit/
      audit.log
      audit-2026-11-29.log.gz
    tasks/
      repository-maven.cleanup-20261129120000.log
      blobstore.compact-20261129130000.log
~~~

Tên archive minh họa; pattern thực tế và rotate phụ thuộc version/configuration. Kiểm tra danh sách log trong instance thay vì suy ra tên file chính xác.

### 2.2. Log Viewer trong UI

Với deployment hỗ trợ UI Log Viewer:

1. Đăng nhập bằng tài khoản quản trị có quyền xem log; tài liệu Sonatype hiện hành nêu quyền nx-all.
2. Mở **Settings → Logs**.
3. Chọn log cần xem.
4. Chọn refresh interval và kích thước nội dung.
5. Có thể thêm marker để đánh dấu điểm bắt đầu điều tra.
6. Download log khi cần phân tích ngoài UI.

Log Viewer hỗ trợ đọc nhanh log hoạt động và lịch sử mà không cần truy cập filesystem. Tuy nhiên, trong môi trường HA, Log Viewer không khả dụng trong UI; log nằm riêng trên từng node. Khi đó phải lấy log từ từng node/persistent volume hoặc hệ thống tập trung. (Sonatype: https://help.sonatype.com/en/logging.html)

### 2.3. Truy cập filesystem và quyền

- Dùng tài khoản vận hành được cấp quyền đọc log/data volume.
- Không cấp quyền ghi/xóa log rộng cho developer.
- Không chạy editor hoặc cleanup thủ công trên file log đang được Nexus ghi.
- Không xóa archive để giải phóng disk nếu chưa xác định retention/legal hold.
- Trong container/Kubernetes, lấy log từ đúng pod/node hoặc persistent volume.
- Không in toàn bộ environment vì có thể làm lộ secret.

## 3. Application log: nexus.log

### 3.1. Vai trò

nexus.log là log ứng dụng chính. Theo tài liệu Sonatype, nó ghi startup/shutdown, hoạt động ứng dụng, warning, error và debug detail. Log thường được rotate/compress hằng ngày.

Dùng nexus.log để tìm:

- Nexus khởi động hoặc shutdown bất thường.
- Lỗi database connection, migration hoặc query.
- Lỗi Blob Store, filesystem/object storage.
- Repository configuration/load errors.
- Exception trong request hoặc background process.
- Task progress hoặc thông báo không được ghi vào task-specific log.
- Memory/worker/thread symptoms được ứng dụng ghi nhận.

### 3.2. Đọc log theo timestamp và context

Ví dụ log giả định:

~~~text
2026-11-30 09:15:12,411+0700 INFO  [qtp123456-78] *SYSTEM org.sonatype.nexus... - Started repository service
2026-11-30 09:16:03,028+0700 WARN  [qtp123456-91] *UNKNOWN org.sonatype.nexus... - Remote request returned 503
2026-11-30 09:16:03,031+0700 ERROR [qtp123456-91] *UNKNOWN org.sonatype.nexus... - Failed to fetch component metadata
~~~

Không giả định mọi log line có cùng format. Khi điều tra, ghi timestamp kèm timezone, thread/context, logger/class và exception cause. Stack trace thường có root cause ở các dòng cuối; chỉ đọc dòng đầu tiên có thể bỏ sót lỗi gốc.

### 3.3. Phân biệt WARN và ERROR

- **WARN:** tình huống bất thường nhưng ứng dụng vẫn tiếp tục. Đánh giá tần suất và tác động.
- **ERROR:** thao tác hoặc chức năng gặp lỗi; không nhất thiết toàn server ngừng hoạt động.
- **INFO:** sự kiện vận hành thông thường.
- **DEBUG/TRACE:** chi tiết chẩn đoán sâu; có thể rất nhiều và có ảnh hưởng hiệu năng/storage.

Một ERROR đơn lẻ không chứng minh outage toàn hệ thống. Đối chiếu request status, repository availability, task state, cluster node và thời gian kéo dài.

## 4. Request log: truy vết truy cập HTTP inbound

### 4.1. request.log ghi những gì?

request.log ghi các request HTTP đi vào Nexus. Tài liệu Sonatype hiện hành mô tả các trường thông thường gồm timestamp, client IP, authenticated user ID nếu xác định được, User-Agent, HTTP status code, bytes sent và tổng response time. Request logging giúp trả lời client nào tải artifact, endpoint nào bị truy cập, request nào trả 401/403/404/5xx và response mất bao lâu. (Sonatype: https://help.sonatype.com/en/logging.html)

### 4.2. Ví dụ đọc request

~~~text
192.0.2.21 - build-agent [30/Nov/2026:09:30:01 +0700] "GET /repository/maven-public/com/acme/lib/1.2/lib-1.2.jar HTTP/1.1" 200 184221 143
192.0.2.35 - release-bot [30/Nov/2026:09:31:42 +0700] "PUT /repository/maven-releases/com/acme/app/2.7/app-2.7.jar HTTP/1.1" 403 721 12
192.0.2.40 - developer [30/Nov/2026:09:33:07 +0700] "GET /repository/npm-public/@acme/ui HTTP/1.1" 404 391 18
~~~

Các dòng giả định minh họa:

- GET 200: request được trả thành công ở tầng HTTP; cần xác minh nội dung nếu nghi dữ liệu sai.
- PUT 403: identity có thể đã được xác thực nhưng không có quyền deploy, hoặc policy chặn request.
- GET 404: có thể package/path không tồn tại, route/repository sai hoặc Nexus không tiết lộ resource; cần kiểm tra bối cảnh.

### 4.3. Đọc latency và bytes

Response time tăng có thể do Nexus xử lý, Blob Store, database, proxy upstream hoặc mạng. Ghép request.log với outbound-request.log để phân biệt:

- Inbound request 5 giây, outbound request cũng 4.8 giây: khả năng chờ upstream/proxy.
- Inbound request 5 giây nhưng không có outbound request: có thể storage/database/metadata, cache hoặc queue.
- Inbound 403 nhanh: thường nên kiểm tra authentication/authorization/policy trước khi tăng timeout.
- Response bytes bằng 0: có thể request failed/no content hoặc endpoint không trả body; không kết luận chỉ từ bytes.

### 4.4. Client IP phía sau reverse proxy

Khi Nexus nằm sau reverse proxy/load balancer, client IP mà request.log ghi có thể là proxy hop nếu header forwarding không được cấu hình/nhận diện phù hợp. Đừng coi IP đó là người dùng gốc nếu chưa kiểm chứng.

Sonatype có hướng dẫn kiểm tra inbound headers qua request.log. Từ Nexus 3.84+, request log pattern được điều khiển bởi Jetty request-log configuration thay vì Logback Access pattern cũ. Nếu cần thêm header, xác định version và đúng file cấu hình trước khi sửa, rồi restart nếu tài liệu yêu cầu. Không log Authorization, Cookie hoặc token chỉ để xác định client. (https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3)

## 5. Outbound request log: Nexus gọi upstream

### 5.1. Khi nào cần outbound-request.log?

Nexus proxy repository thực hiện request ra remote repository khi cần fetch artifact/metadata hoặc refresh cache. outbound-request.log giúp biết Nexus gọi URL nào, bằng method nào, thời gian và kết quả.

Theo Sonatype, outbound-request.log được rotate hằng ngày, archive được compress và mặc định duy trì 90 ngày. Nó ghi timestamp, authenticated user ID, method, URL, status, bytes gửi/nhận và response time. (https://help.sonatype.com/en/logging.html)

### 5.2. Ví dụ

~~~text
2026-11-30 09:40:01 GET https://repo.maven.apache.org/maven2/... 200 ...
2026-11-30 09:41:10 GET https://registry.npmjs.org/@acme%2fui 429 ...
2026-11-30 09:42:20 GET https://pypi.org/simple/sample/ 407 ...
~~~

Dấu hiệu điều tra:

- **407:** outbound proxy yêu cầu authentication hoặc credential sai.
- **403:** proxy hoặc upstream từ chối theo policy/identity.
- **429:** rate limit từ upstream hoặc proxy.
- **5xx:** upstream/gateway/proxy gặp lỗi.
- **3xx:** redirect; cần xác định host đích tiếp theo.
- **Timeout/SSL exception:** kiểm tra DNS, egress route, proxy CONNECT, CA trust và latency.

Request outbound không xuất hiện chưa chắc là lỗi: artifact có thể được phục vụ từ cache/hosted, request bị từ chối trước remote, hoặc endpoint không cần upstream.

### 5.3. Ghép inbound với outbound

1. Lấy timestamp, URI, user, IP và status từ request.log.
2. Tìm cùng khoảng thời gian ở outbound-request.log.
3. So URL upstream, status và response time.
4. Đối chiếu enterprise proxy/firewall access log.
5. Kiểm tra nexus.log cho stack trace hoặc repository state.
6. Nếu liên quan thay đổi cấu hình, xem audit.log.

Đặt cùng timezone khi phân tích. Clock skew giữa Nexus node, proxy và CI runner có thể làm lệch timeline; đồng bộ NTP cho mọi thành phần.

## 6. Task logs: theo dõi maintenance và background jobs

### 6.1. Task log nằm ở đâu?

Task logs nằm trong:

~~~text
$data-dir/log/tasks/
~~~

Mỗi lần task chạy có log riêng, tên thường gồm task type/internal name và thời điểm bắt đầu. Ví dụ:

~~~text
repository-maven.purge-unused-snapshots-20261130120000.log
blobstore.compact-20261130130000.log
repository.cleanup-20261130140000.log
~~~

Tài liệu Sonatype nói output task được ghi vào log riêng và nexus.log; một số task chỉ ghi vào nexus.log. Task log mặc định được cấu hình xóa sau 30 ngày theo trang Tasks, trong khi application/request/audit logs thường có retention/archive khác. Xác minh thực tế và không giả định mọi loại log giữ 90 ngày. (https://help.sonatype.com/en/tasks.html)

### 6.2. Điều tra task fail

Khi cleanup/compact task fail:

- Xác định task name, repository/blob store, node và execution start time.
- Đọc task log cụ thể.
- Ghép nexus.log trong cùng thời điểm.
- Kiểm tra task schedule, overlap và cancellation.
- Kiểm tra database/blob storage capacity và permission.
- Xác minh task có hoàn thành một phần hay đã rollback.
- Không chạy lặp nhiều lần trước khi hiểu state của lần trước.

Với task dài, Nexus có thể ghi progress vào nexus.log theo chu kỳ. Task log chứa detail riêng của task; log chính có thể ghi trạng thái tổng thể.

### 6.3. Task scheduling và audit

Audit events có thể ghi task created/scheduled/started/finished/failed/canceled. Ghép audit với task log để biết ai tạo hoặc thay lịch task, khi nào nó chạy và kết quả cuối.

## 7. Audit log: ai đã thay đổi gì?

### 7.1. Audit capability

Theo Sonatype, audit được cung cấp thông qua Audit capability; capability này được tạo và bật mặc định trong cấu hình được mô tả. Khi enabled, Nexus ghi một audit item mỗi khi user hoặc internal process thay đổi cấu hình Nexus hoặc thêm/xóa asset/component. Log nằm tại:

~~~text
$data-dir/log/audit/audit.log
~~~

Audit log được rotate hằng ngày và tài liệu mô tả giữ tối đa 90 ngày. Mỗi dòng là một JSON message độc lập, thuận tiện cho line-by-line parsing và đưa vào SIEM. (https://help.sonatype.com/en/auditing.html)

### 7.2. JSON event fields

Một audit event có thể chứa:

| Field | Ý nghĩa |
|---|---|
| timestamp | Thời điểm event xảy ra |
| nodeId | Node phát sinh event, dùng correlate HA |
| initiator | User/host khởi tạo hoặc internal process |
| domain | Nhóm chức năng tạo event |
| type | created, updated, deleted, purged, changed hoặc loại tương ứng |
| context/data | Thông tin bổ sung về resource/action |

Field có thể khác theo event/domain/version; parser phải chịu được optional fields. Không giả định mọi event có username, IP, repository name hoặc request URI.

### 7.3. Nhóm event cần quan sát

Một số domain/event Sonatype liệt kê:

- **repository.asset / repository.component:** asset/component created, updated, deleted.
- **security.user / security.role / security.privilege:** danh tính, role và permission thay đổi.
- **security.user-role-mapping:** user/group role assignment thay đổi.
- **security.realm / security.anonymous:** authentication realm hoặc anonymous settings đổi.
- **CleanupPolicy:** policy created, updated, deleted.
- **tasks:** scheduled, started, finished, failed, cancel-requested, canceled.
- **blobstore:** blob store created/updated/deleted/started/stopped.
- **httpclient / logging:** HTTP config hoặc logging config thay đổi.
- **security.sslcertificate:** CA/certificate được thêm hoặc xóa.
- **replication / RoutingRule:** replication hoặc routing settings thay đổi.

Danh mục event có thể mở rộng theo version. Dùng audit log như bằng chứng thay đổi, nhưng không coi nó là access log đầy đủ cho mọi GET/download. (https://help.sonatype.com/en/auditing.html)

### 7.4. Audit khác request log

Audit log tập trung vào sự kiện thay đổi/configuration và một số security events. Request log ghi HTTP request inbound. Download Maven thành công có thể xuất hiện trong request.log nhưng không tạo audit event component change. Role update có thể xuất hiện trong audit.log dù request.log không nói chi tiết nội dung thay đổi.

Với điều tra access, cần request log. Với điều tra ai đã đổi quyền/repository/policy, cần audit log. Dùng cả hai khi cần timeline hoàn chỉnh.

## 8. Audit logging chỉ ở INFO: một lỗi cấu hình có thể làm mất audit

Đây là điểm cần chú ý khi chỉnh logger.

Tài liệu Sonatype nói audit events được ghi ở mức **INFO**. Nếu ROOT logger hoặc audit logger bị đặt ở WARN, ERROR hoặc OFF, audit events có thể không được ghi vào audit.log. Đặt ROOT ở DEBUG không phải cách thay thế audit pipeline; DEBUG chỉ làm tăng application log và không sửa audit configuration. (https://help.sonatype.com/en/logging.html; https://help.sonatype.com/en/logging-configuration.html)

Thực hành an toàn:

- Giữ logger audit ở mức INFO theo cấu hình hỗ trợ.
- Không đặt ROOT ở WARN/ERROR nếu điều đó làm mất audit events.
- Trước thay đổi logging, xác định logger cụ thể thay vì sửa ROOT.
- Sau thay đổi, tạo event test trong staging và xác minh audit line được ghi.
- Cảnh báo nếu audit file không tăng trong khi có thay đổi quyền/cấu hình.
- Theo dõi dung lượng và retention để audit không lấp đầy volume.

Nếu nghi audit bị mất do logger config, kiểm tra logging UI, overrides file/HA database config và lịch sử thay đổi. Chỉnh cấu hình chỉ sau khi biết deployment model và version.

## 9. Cấu hình log level và Logback

### 9.1. Các log level

| Level | Mức chi tiết | Dùng khi |
|---|---|---|
| TRACE | Cao nhất | Theo dõi gần như từng bước thực thi trong thời gian rất ngắn |
| DEBUG | Rất chi tiết | Điều tra cụ thể package/class/request |
| INFO | Bình thường | Hoạt động vận hành và audit theo cấu hình |
| WARN | Cảnh báo | Bất thường nhưng service vẫn tiếp tục |
| ERROR | Lỗi | Chức năng/operation gặp sự cố |

Nexus dùng Logback. Tài liệu Sonatype mô tả:

- File cấu hình mặc định: installation directory, thường là $install-dir/etc/logback/logback.xml.
- File override: $data-dir/etc/logback/logback-overrides.xml, thay đổi logger và tồn tại qua restart/upgrade.
- HA deployment có thể lưu logger overrides trong bảng database logging_overrides để thống nhất cấu hình cluster.

Vị trí và persistence phụ thuộc deployment/version. Không sửa logback.xml mặc định nếu chỉ cần một override được hỗ trợ. (https://help.sonatype.com/en/logging.html)

### 9.2. Chỉnh logger trong UI

Ở deployment có Logging UI:

1. Mở phần Settings → Logging.
2. Tìm logger theo package/class cần chẩn đoán.
3. Ghi lại level hiện tại.
4. Chọn DEBUG/TRACE chỉ cho logger cụ thể nếu thực sự cần.
5. Theo dõi dung lượng và performance.
6. Sau khi có đủ bằng chứng, trả logger về mức ban đầu.
7. Reset to Default Levels chỉ khi hiểu reset ảnh hưởng cấu hình nào; file override thủ công có thể không bị xóa bởi thao tác reset UI.

Không đặt ROOT=DEBUG cho toàn bộ production chỉ để tìm một lỗi request. Sonatype cảnh báo logger verbose có thể tạo log lớn và ảnh hưởng hiệu năng; chỉ tăng level trong thời gian chẩn đoán rồi hạ về mặc định. (https://help.sonatype.com/en/logging.html)

### 9.3. Custom logger và persistence

Trước khi thêm logger mới:

- Biết package logger chính xác.
- Nêu symptom cần chẩn đoán.
- Xác định thời lượng.
- Ước lượng log volume.
- Xác định nơi log sẽ được thu thập.
- Có người chịu trách nhiệm tắt/rollback.
- Kiểm tra thay đổi còn hiệu lực sau upgrade và HA restart.

Không copy file Logback của version khác vì class/appender có thể thay đổi.

## 10. Request log pattern và header visibility

### 10.1. Khi cần thêm header

request.log mặc định ghi một tập field hữu ích. Đôi khi cần xác định reverse proxy có chuyển tiếp đúng Host/User-Agent/X-Forwarded-For hay không. Có thể điều chỉnh request-log pattern theo hướng dẫn Sonatype, nhưng cấu hình thay đổi theo version.

### 10.2. Khác biệt Nexus 3.84+

Sonatype Support cập nhật ngày 29-01-2026: request logging trước đây dùng Logback Access pattern trong file:

~~~text
$install-dir/etc/logback/logback-access.xml
~~~

Với Nexus version mới hơn, ví dụ 3.84+, request.log format được điều khiển bởi Jetty request log config trong:

~~~text
$install-dir/etc/jetty/jetty-requestlog.xml
~~~

Pattern Jetty có token riêng như client address, Nexus user attribute, request URI, status, bytes, elapsed time, User-Agent, Host và thread name. Đừng áp pattern Logback Access cũ vào file Jetty mới hoặc ngược lại. Sau thay đổi, restart theo hướng dẫn và xác minh log trên staging. (https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3)

### 10.3. Không log secret/header nhạy cảm

Không thêm các header như Authorization, Cookie, proxy-authorization hoặc custom token vào pattern request log. Header có thể chứa credential bearer/basic hoặc session. Nếu cần kiểm chứng reverse proxy, chỉ log field không nhạy cảm và dùng dữ liệu test đã loại bỏ secret.

## 11. HA, Kubernetes và log aggregation

### 11.1. HA: từng node có log riêng

Trong HA deployment:

- Mỗi node có log files riêng.
- Log Viewer trong UI không khả dụng theo tài liệu Sonatype.
- Audit event có thể chứa nodeId để correlate.
- Logging overrides có thể được lưu trong database để cluster-wide consistency.
- Thu thập log từ mọi node trước khi kết luận cluster không ghi event.

Nếu request vào node A nhưng tác vụ nội bộ chạy trên node B, chỉ xem một node có thể bỏ sót evidence. Dùng nodeId, timestamp, thread/context và request correlation để ghép.

### 11.2. Kubernetes

Trong Kubernetes, log có thể nằm trên persistent volume mount của mỗi pod; đường dẫn phổ biến được Sonatype hỗ trợ đề cập là /nexus-data/log, nhưng cần xác nhận volume mount thực tế.

Quy trình:

1. Liệt kê pod/node và xác định pod nhận request.
2. Kiểm tra log directory của từng pod.
3. Thu thập nexus.log, request.log, audit.log và task logs.
4. Ghi pod name, node, timestamp và image/version.
5. Đưa log vào hệ thống tập trung trước khi pod bị replace.
6. Theo dõi persistent volume capacity; log có thể làm đầy volume riêng dù Blob Store còn chỗ.

Task logs không nhất thiết có rotation giống log ứng dụng khác. Sonatype Support khuyến nghị đo kích thước log thực tế và tính volume theo tốc độ tăng, thời gian retention cùng buffer; không dựa vào một con số cố định cho mọi workload. (https://support.sonatype.com/hc/en-us/articles/33001487373715-How-to-resize-Persistent-Volumes-in-a-Nexus-Repository-HA-Kubernetes-Deployment)

### 11.3. Centralized logging

Đẩy log tới SIEM/ELK/OpenSearch/Splunk hoặc nền tảng logging của tổ chức giúp tìm kiếm xuyên node, alert theo auth failure/5xx/task failure, lưu audit lâu hơn retention local, correlate với CI/CD/reverse proxy/firewall/IdP và bảo vệ bằng RBAC/immutability.

Pipeline log shipping cần xử lý multiline stack trace, compressed archive, JSON audit line và timezone. Không parse mọi file bằng cùng regex: audit là JSON line, request log là access pattern, nexus.log có stack trace multiline.

### 11.4. S3 và cloud logging

Tài liệu Sonatype Logging mô tả custom log appender đẩy/rollover log tới S3 là Pro Feature. Log Management API có phạm vi Nexus Repository Cloud/entitlement cụ thể; không giả định API này sẵn có cho Self-Hosted. Kiểm tra license và schema phiên bản trước khi thiết kế. (https://help.sonatype.com/en/logging.html; https://help.sonatype.com/en/log-management-api.html)

## 12. Log Management API và khác biệt Self-Hosted/Cloud

Sonatype có trang Log Management API với endpoint truy vấn/tải log theo giờ, loại log và pagination. Tài liệu hiện hành ghi API này cho Nexus Repository Cloud và entitlement được nêu; endpoint dùng type AUDIT hoặc REQUESTS, cùng quyền nexus:logging:read/nx-logging-read.

Ví dụ endpoint theo documentation:

~~~http
GET /service/rest/v1/logs/{type}/{year}/{month}/{day}/{hour}?page=1&size=50
~~~

Không áp dụng ví dụ này cho mọi Self-Hosted Nexus. Self-Hosted thường đọc file từ data directory/Log Viewer hoặc tích hợp log shipping; Cloud có API/tenant storage riêng. Kiểm tra API Reference và quyền đúng tenant trước khi automation. (Sonatype: https://help.sonatype.com/en/log-management-api.html)

## 13. Bảo mật, privacy và retention của log

Log là dữ liệu vận hành nhạy cảm. Request log có thể chứa client IP, username, URI, User-Agent và repository path; audit log có thể thể hiện ai thay đổi quyền, repository, certificate hoặc asset; stack trace có thể vô tình in URL/parameter. Bảo vệ log như một nguồn dữ liệu production.

### 13.1. Quyền truy cập

- Chỉ platform/security/SRE cần thiết được đọc audit và request log.
- Log Viewer privilege có thể rất rộng; hạn chế quyền nx-all.
- Dùng RBAC trên SIEM và audit hoạt động truy vấn/export.
- Không để developer tải archive chứa log toàn tổ chức nếu không cần.
- Mã hóa log at rest và in transit khi chuyển tới storage ngoài.
- Có quy trình legal hold và export cho incident.

### 13.2. Không để credential vào log

Không log password, token, Authorization, Cookie, proxy credential, signing key hoặc secret trong query string. Cấu hình client không gửi credential qua URL. Khi chia sẻ log support, redact username/email, IP, repository path nhạy cảm, header/token/cookie và hostname nội bộ nếu không liên quan.

Redaction không được làm mất timestamp/status/correlation fields cần điều tra.

### 13.3. Retention và dung lượng

Tài liệu Sonatype mô tả application/request/audit log được rotate/compress hằng ngày và thường có 90 ngày lịch sử trong cấu hình mặc định; task logs có retention riêng, trang Tasks nêu 30 ngày. Cần xác minh logback overrides, deployment version và retention thực tế.

Công thức ước lượng:

~~~text
Estimated log volume =
  average daily log size
  x retained days
  x growth/burst factor
~~~

Ví dụ nếu trung bình 120 MB/ngày, giữ 90 ngày và dùng buffer 1.5:

~~~text
120 MB x 90 x 1.5 = 16,200 MB
~~~

Đây là ước lượng sơ bộ; workload peak, DEBUG logging và task output có thể làm log lớn hơn. Theo dõi filesystem/PV free space và alert trước khi volume đầy.

### 13.4. Audit retention dài hơn local

Nếu compliance yêu cầu giữ audit lâu hơn default local retention:

1. Ship audit.log ra hệ thống tập trung hoặc archive đã phê duyệt.
2. Giữ JSON nguyên bản cùng timestamp/nodeId.
3. Đảm bảo archive immutable hoặc có access audit.
4. Thiết lập retention/legal hold theo chính sách.
5. Test truy xuất lại một event lịch sử.
6. Ghi rõ log archive source/version/tenant.

Không tăng retention local vô hạn nếu volume không đủ.

## 14. Điều tra sự cố theo tình huống

### 14.1. Maven download trả 403

1. Tìm request trong request.log theo URI, user, IP và time.
2. Xác định request GET hay PUT và repository endpoint.
3. Kiểm role/privilege của user và group membership.
4. Xem audit.log có thay đổi role/privilege/user gần thời điểm lỗi không.
5. Nếu endpoint proxy, xem outbound-request.log có request upstream không.
6. Kiểm nexus.log cho authorization/repository errors.
7. Test lại bằng consumer account sau khi sửa quyền.

403 không tự chứng minh thiếu read; policy, routing, content selector hoặc upstream restriction cũng có thể liên quan.

### 14.2. Proxy repository trả 502/504

1. Tìm inbound request trong request.log.
2. Tìm outbound URL/status/latency trong outbound-request.log.
3. Đối chiếu enterprise proxy access log.
4. Kiểm DNS, connect timeout, TLS/CA, upstream health.
5. Xem cache hit/miss để tránh kiểm thử nhầm request không ra mạng.
6. Kiểm nexus.log và repository remote settings.
7. Thử lại bằng artifact/coordinate test có thể tái hiện.

### 14.3. Repository bị xóa hoặc cấu hình thay đổi

1. Tìm audit event domain repository/blobstore/CleanupPolicy.
2. Đọc timestamp, nodeId, initiator, type và data/context.
3. Tìm user/role mapping hoặc service account tương ứng.
4. Đối chiếu request.log cho endpoint thao tác.
5. Kiểm tasks log nếu thay đổi do scheduled task.
6. Kiểm change ticket/CI run.
7. Nếu xóa nhầm, dừng task liên quan và làm theo restore/recovery runbook.

### 14.4. Cleanup task chạy nhưng disk không giảm

1. Đọc task log để xem component có được soft-delete không.
2. Kiểm task unused asset cleanup nếu cần.
3. Kiểm task compact blob store theo Blob Store.
4. Đối chiếu blob metrics và filesystem/object storage.
5. Kiểm task có fail/timeout/overlap không.
6. Không kết luận cleanup không chạy chỉ vì disk bytes chưa giảm ngay.

### 14.5. Nghi ngờ tài khoản bị chiếm

1. Bảo toàn request.log và audit.log trên mọi node.
2. Tìm login failure/success-related audit event có sẵn theo version.
3. Tìm request bất thường: IP, User-Agent, endpoint, giờ, volume và status.
4. Tìm thay đổi user, role, privilege, realm, anonymous settings và SSL certificates.
5. Xác định component/asset upload hoặc delete trong khoảng thời gian liên quan.
6. Phối hợp revoke/rotate credential theo incident process.
7. Export evidence có checksum, timestamp và chain of custody.
8. Không chỉnh log gốc; phân tích trên bản copy đã kiểm soát.

Audit event và request log có thể không bao gồm toàn bộ xác thực/GET theo cùng mức detail. Nếu điều tra incident, ghép với IdP, reverse proxy, firewall, CI logs và endpoint protection.

## 15. Alert và dashboard vận hành

Một dashboard thực dụng có thể gồm:

| Chỉ số/Alert | Nguồn | Tín hiệu cần xem |
|---|---|---|
| HTTP 5xx rate | request.log/metrics | Nexus hoặc upstream không ổn định |
| 401/403 spike | request.log + audit/IdP | Credential hoặc authorization issue |
| Request latency p95/p99 | request.log/metrics | Storage, DB, network hoặc upstream |
| Outbound 4xx/5xx/timeout | outbound-request.log | Proxy/upstream problems |
| Task failure | task logs + audit | Cleanup/compact/maintenance không hoàn thành |
| Audit log stalled | audit.log | Audit capability/logger/volume issue |
| Nexus startup/restart | nexus.log | Crash loop, upgrade hoặc container restart |
| Log/PV disk usage | filesystem/PV metrics | Nguy cơ volume đầy |
| Repository unavailable | health/status + request | Consumer impact |
| Blob Store growth | storage metrics | Capacity/retention pressure |

Không alert theo một dòng ERROR đơn lẻ nếu chưa đánh giá baseline. Dùng rate, window và severity. Alert audit log không có event phải dựa trên synthetic change test hoặc kiểm tra định kỳ; repository có thể không thay đổi trong khoảng thời gian bình thường.

## 16. Bài tập thực hành

### Bài 1 — Truy vết một request Maven

Thực hiện một download từ maven-public bằng test user:

1. Ghi URL, user, thời gian và client IP.
2. Tìm request trong request.log.
3. Kiểm tra status, bytes và elapsed time.
4. Xác định cache hit hay proxy outbound.
5. Tìm outbound-request.log nếu có.
6. Viết timeline một dòng cho request.

**Kết quả:** xác định client, endpoint, response và có/không có remote fetch.

### Bài 2 — Điều tra 403 sau thay đổi role

Tạo role test, thay privilege trên staging, rồi thử download bằng consumer user. Tìm audit event security.role/privilege/user-role-mapping, request log 403 và mô tả nguyên nhân. Khôi phục role sau test.

### Bài 3 — Task cleanup thất bại

Chạy cleanup task trên repository staging, tạo tình huống task fail có kiểm soát. Đọc task log, nexus.log và audit event; phân biệt task đã schedule, started, failed hay canceled.

### Bài 4 — Audit logger không ghi event

Trong staging, kiểm tra audit logger ở INFO. Thử thay ROOT level sang WARN trong môi trường disposable và quan sát ảnh hưởng; khôi phục cấu hình ngay. Viết checklist tránh vô tình mất audit production.

### Bài 5 — HA log correlation

Giả lập request tới load balancer và xác định node nhận request. Thu thập request/audit log từ tất cả node; ghép bằng timestamp, nodeId và URI. Chứng minh chỉ đọc một node có thể bỏ sót event.

### Bài 6 — Log privacy

Tạo request test có header Authorization giả. Kiểm tra request logging không ghi credential. Nếu cần tùy chỉnh pattern để xem User-Agent/Host, xác nhận không log header nhạy cảm và lưu redaction policy.

### Bài 7 — Capacity planning cho log volume

Đo log size trong một khoảng đại diện; ước lượng 90 ngày và buffer. Tính PV/disk cần thiết, alert threshold và phương án ship/archive log ngoài Nexus.

## 17. Checklist nghiệm thu

- [ ] Đã xác định data directory và vị trí log của từng node.
- [ ] Phân biệt nexus.log, request.log, outbound-request.log, audit.log, task logs và jvm.log.
- [ ] Người đọc log được giới hạn theo RBAC/need-to-know.
- [ ] Log Viewer hoạt động ở deployment hỗ trợ; HA có quy trình lấy log từng node.
- [ ] Request log đủ timestamp, client/user, URI, status, bytes và latency theo nhu cầu.
- [ ] Đã kiểm tra reverse proxy headers/client IP, không đoán IP gốc.
- [ ] Outbound request được correlate với proxy/upstream khi điều tra.
- [ ] Task logs được giữ đủ lâu cho maintenance/incident.
- [ ] Audit capability được bật và audit logger không bị đặt WARN/ERROR/OFF.
- [ ] Audit JSON parser xử lý optional fields và nodeId.
- [ ] Có kiểm tra audit synthetic hoặc change event định kỳ.
- [ ] Logging level chỉ tăng ở logger cụ thể, trong thời gian giới hạn.
- [ ] Request log pattern phù hợp version, đặc biệt khác biệt Nexus 3.84+.
- [ ] Không ghi Authorization, Cookie, token, password hoặc secret vào log.
- [ ] HA/Kubernetes thu thập log từ mọi node/pod trước khi bị thay thế.
- [ ] Retention của application/audit/request/task logs đã được xác minh riêng.
- [ ] Có log aggregation/SIEM, mã hóa, RBAC và legal hold.
- [ ] Disk/PV usage có dashboard và alert.
- [ ] Có runbook cho 403, 5xx, proxy, task failure, cleanup và account compromise.
- [ ] Evidence export có timestamp, nguồn, checksum và chain of custody.
- [ ] Cloud Log Management API chỉ dùng khi entitlement/deployment hỗ trợ.

## Tài liệu tham khảo chính thức

1. [Sonatype — Logging](https://help.sonatype.com/en/logging.html): log files, data directory, Log Viewer, Logback, logger levels, HA và S3 appender.
2. [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html): Audit capability, audit.log, JSON attributes và event types.
3. [Sonatype — Logging Configuration](https://help.sonatype.com/en/logging-configuration.html): audit level INFO, file/DB destination và logger configuration.
4. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task execution logs, location và retention.
5. [Sonatype Support — Inspecting Inbound Request Headers](https://support.sonatype.com/hc/en-us/articles/115009807628-Inspecting-Inbound-Request-Headers-in-Nexus-Repository-3): request log pattern và khác biệt Jetty ở Nexus 3.84+.
6. [Sonatype — Log Management API](https://help.sonatype.com/en/log-management-api.html): Cloud log query/download, permissions và pagination.
7. [Sonatype Support — Resize Persistent Volumes in Nexus Repository HA Kubernetes](https://support.sonatype.com/hc/en-us/articles/33001487373715-How-to-resize-Persistent-Volumes-in-a-Nexus-Repository-HA-Kubernetes-Deployment): log directory, per-pod PV và log sizing.
