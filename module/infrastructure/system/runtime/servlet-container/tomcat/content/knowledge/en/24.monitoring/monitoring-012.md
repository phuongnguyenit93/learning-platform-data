# Thu thập bằng chứng trước khi khởi động lại

Khi Apache Tomcat chậm, không phản hồi, trả nhiều 5xx, tăng bộ nhớ bất thường hoặc có dấu hiệu deadlock, **khởi động lại JVM** thường giúp phục hồi tạm thời. Nhưng restart cũng xóa phần lớn trạng thái đang sống: thread stacks, lock contention, pool connections, số liệu tích lũy trong process, thông tin session trong RAM và dấu vết của tiến trình đang gặp lỗi. Nếu chỉ restart rồi thấy dịch vụ “đã khỏe”, đội vận hành có thể bỏ lỡ cơ hội xác định nguyên nhân thực sự, khiến cùng sự cố tái diễn.

Nguyên tắc của bài này là: **ưu tiên an toàn dịch vụ và người dùng, nhưng cố gắng lưu bằng chứng dễ mất trước khi restart**. Không được giữ dịch vụ đang mất khả dụng kéo dài chỉ để thu một heap dump nhiều gigabyte; cũng không nên restart ngay mà chưa ghi lại thời điểm, process identity, một vài ảnh chụp trạng thái và log hiện có khi điều kiện cho phép.

Phạm vi là vận hành Tomcat như servlet container Java: từ Connector/HTTP threads, Servlet, ứng dụng WAR, session và JNDI DataSource tới GC, native memory, reverse proxy, database, Kubernetes và hệ thống cảnh báo.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao restart làm mất những loại bằng chứng quan trọng.
- Chọn mức thu thập **nhanh, tối thiểu, mở rộng** dựa trên mức ảnh hưởng và ngân sách thời gian.
- Ghi nhận UTC timeline, Tomcat instance, JVM PID, phiên bản, deployment và triệu chứng trước khi thay đổi hiện trạng.
- Thu thập thread dumps bằng `jcmd`, phân biệt dump platform threads và virtual threads.
- Ghi nhận CPU/memory/GC, file descriptors, TCP connections, Tomcat JMX, session và JDBC pool.
- Lấy log Tomcat, access log, GC log, proxy, OS, database và log container đúng giai đoạn sự cố.
- Xác định khi nào JFR recording có sẵn hữu ích và khi nào **không** nên chạy heap dump/full GC.
- Bảo vệ bằng chứng chứa dữ liệu cá nhân, JWT, secrets hoặc tên lớp/phương thức nội bộ.
- Thực hiện restart/rolling recovery có kiểm soát và **so sánh trước–sau**, không kết luận đã sửa gốc.
- Lập biên bản incident, giả thuyết có bằng chứng và kế hoạch điều tra/khắc phục dài hạn.

## 1. Vì sao bằng chứng phải được thu trước restart?

Một tiến trình JVM đang sống chứa những dữ liệu chỉ tồn tại trong khoảng thời gian hiện tại:

~~~text
Phát hiện sự cố                    Restart JVM
       |                               |
       v                               v
  Tomcat đang lỗi  -- thu thập -->  Tomcat mới
       |              |                |
       |              +-- thread dumps |   thread IDs, locks,
       |              +-- GC/heap      |   counters, connections
       |              +-- pool/FDs     |   và trạng thái RAM
       |              +-- log/timeline |   đã thay đổi hoặc mất
       v                               v
 Bằng chứng về nguyên nhân        Chỉ còn hậu quả/diễn biến mới
~~~

| Bằng chứng | Trước restart | Sau restart |
|---|---|---|
| Thread state, stack trace, lock owner/deadlock | Thể hiện tình trạng đang gặp | **Mất**; JVM mới có thread khác |
| CPU theo thread (OS TID/NID), lịch sử GC trong JVM | Có thể chụp hoặc đo | Counters process mới thường reset |
| Heap đang sống, objects giữ reference | Có thể phân tích nếu có snapshot | Heap cũ không còn, trừ dump đã được lưu |
| JDBC pool, connection waiters, socket đang mở | Có thể quan sát hiện trạng | Được khởi tạo lại; triệu chứng có thể biến mất |
| Tomcat JMX request/error counters | Số liệu từ lần khởi động trước | Thường bắt đầu lại từ 0 |
| `HttpSession` trong RAM | Có thể mất/đổi trạng thái | Tùy persistence/cluster, không bảo đảm phục hồi |
| Access/JULI/GC log đã ghi ra durable storage | Có thể tồn tại | Có thể còn nếu đúng volume/retention; có thể bị rotate/xóa |
| Metrics, trace và proxy logs đã gửi về kho tập trung | Thường còn | Phụ thuộc thời gian giữ và collector |
| Container/pod/host identity, OOMKilled reason | Có trước khi đối tượng bị thay | Pod mới có UID khác; một số event/log cũ có thể mất |

**Không nhầm “Tomcat restart thành công” với “root cause đã được sửa”.** Restart thường xóa lock contention, leak tích lũy, hung request hoặc connection hỏng; khi workload quay lại, lỗi có thể tái phát.

### 1.1. Restart, reload và redeploy khác nhau

- `systemctl restart ...` hoặc khởi động lại container/pod: thay JVM process/PID, reset hầu hết trạng thái RAM của tiến trình.
- `Manager /reload`: stop/start một web application, thay webapp classloader; **không** khởi động lại toàn JVM hoặc mọi Connector.
- `Manager /stop` và `/start`: dừng/chạy Context, có thể tác động session của ứng dụng.
- `Manager /undeploy`: có thể xóa WAR/thư mục ứng dụng; **không** dùng để “làm mới” một cách tùy tiện khi điều tra.

Xác định đúng loại thay đổi dự kiến ngay trong incident ticket; các trạng thái bị mất và cách thu thập bằng chứng không hoàn toàn giống nhau.

## 2. Nguyên tắc “khôi phục dịch vụ” và “giữ bằng chứng” không đối lập

Trong incident thực tế, người vận hành phải cân bằng hai mục tiêu:

1. **Khôi phục an toàn** để giảm tác động cho người dùng.
2. **Giữ bằng chứng đủ tin cậy** để giải thích sự cố và ngăn tái phát.

Không có quy tắc “luôn phải lấy đủ ba thread dump và heap dump trước restart”. Mức thu thập phụ thuộc severity, có node dự phòng hay không, mức nguy hiểm của lệnh và chính sách bảo mật.

| Tình trạng | Ưu tiên | Ví dụ bằng chứng phù hợp |
|---|---|---|
| Outage nghiêm trọng, không còn node khỏe | Khôi phục ngay sau snapshot tối thiểu nếu có thể | UTC timestamp, PID, logs/metrics hiện hữu, **một** thread dump nếu JVM còn đáp ứng |
| Nhiều node, có thể drain một node lỗi | Cách ly node lỗi và thu thập có kiểm soát | 2–3 thread dumps, OS/JMX snapshots, GC, logs, JFR sẵn có |
| Chậm dần nhưng còn phục vụ | Thu thập theo nhịp và so với baseline | CPU per thread, heap/GC, pool waiters, p95/p99, proxy/DB |
| OOMKilled/process đã chết | Không còn JVM để attach | Previous container logs, crash/OOM files đã tồn tại, kernel/cgroup metrics, events |
| Có nghi ngờ lộ secrets/forensics bảo mật | Phối hợp incident security | Chỉ thu dữ liệu được phép, hạn chế thay đổi, bảo quản và kiểm soát chain of custody |

Nếu một thao tác chẩn đoán có nguy cơ làm dịch vụ mất khả dụng nặng hơn, **dừng thu thập ở mức tối thiểu** và tiến hành phục hồi theo quyền phê duyệt hiện có. Ghi rõ phần bằng chứng chưa thể lấy và nguyên nhân.

### 2.1. Ba mức thu thập gợi ý

| Mức | Phù hợp | Nội dung |
|---|---|---|
| A — Tối thiểu | Cần phục hồi gấp | Timestamp UTC, node/PID, alert/metrics snapshot, log gần sự cố, một thread dump nếu khả thi |
| B — Chuẩn | Có thời gian, một node vẫn ổn định | A + hai/ba thread dumps cách nhau, GC/JMX/OS snapshot, proxy/DB, socket/FD và JFR đang chạy |
| C — Chuyên sâu | Đã cô lập node hoặc có phê duyệt | B + heap histogram/dump, profiling hoặc bật recording mới với đánh giá tài nguyên |

Mức C **không** là mặc định production. Lệnh sinh heap dump có thể cần dung lượng tương đương heap, gây pause, làm đĩa đầy hoặc chứa dữ liệu cực kỳ nhạy cảm.

## 3. Tạo timeline và xác định chính xác instance

Trước lệnh nào có thể thay đổi process, ghi nhận các thông tin tối thiểu:

| Trường | Ví dụ giả lập | Mục đích |
|---|---|---|
| Thời điểm phát hiện | `2026-11-28T10:12:31Z` | Nối alert, access log và trace |
| Environment/region | `prod/region-a` | Tránh thao tác sai môi trường |
| Hostname/node/pod/container ID | `app-node-03`, `pod-uid-...` | Phân biệt node cũ/mới |
| Service/Context | `Tomcat /catalog` | Tập trung vào ứng dụng liên quan |
| JVM PID và start time | `pid=18452`, `lstart=...` | Tránh attach nhầm process khi PID bị tái sử dụng |
| Tomcat/JDK version | `Tomcat 11.x, JDK 21/25` | Xác định diagnostic commands tương thích |
| WAR release/image digest | `catalog build 2026.11.28-2` | So với thay đổi gần nhất |
| Triệu chứng | `p99 tăng, 502/504, busy threads 200/200` | Ghi quan sát, không ghi kết luận vội |
| Mức tác động | `1/4 nodes, checkout errors 15%` | Cơ sở quyết định restart/drain |
| Người phụ trách/quyết định | `incident commander, change ticket` | Audit và bàn giao |

Ghi thời gian **UTC ISO 8601**, vì proxy, DB và application logs có thể ở múi giờ khác nhau. Nếu đồng hồ máy bị lệch, ghi offset/time skew hoặc đo chênh thời gian với hệ thống monitoring; không ép các timestamp không chắc chắn khớp nhau.

### 3.1. Tránh PID nhầm

Máy Linux có thể chạy nhiều Java processes: Tomcat chính, công cụ build, agent hoặc ứng dụng khác. Trước khi gọi `jcmd`, xác định PID thật từ service manager, process supervisor hoặc container namespace:

~~~bash
# MINH HỌA Linux với service systemd tên tomcat.
# Thay unit theo hệ thống thực tế, xác minh PID đó là JVM Tomcat.
systemctl show -p MainPID --value tomcat

# Ghi thông tin tiến trình, không in toàn bộ command line/env.
ps -p 18452 -o pid,ppid,user,lstart,etime,%cpu,%mem,rss,nlwp,stat,comm
~~~

`18452` chỉ là PID giả định. **Không** chạy `jcmd 0 ...` để gửi lệnh tới mọi JVM hoặc dùng tên class mơ hồ nếu không biết có bao nhiêu process khớp. Tránh xuất `/proc/PID/environ`, `jcmd VM.system_properties` hay command line đầy đủ vào kho bằng chứng theo mặc định: chúng có thể chứa password, token, JDBC URL và system properties nhạy cảm.

### 3.2. Ghi metadata về quyền thu thập

Xác minh tài khoản chạy Tomcat và người thu thập được phép sử dụng diagnostic attach. `jcmd` thường cần cùng effective user/group với process đích và phải chạy trong môi trường có thể nhìn thấy JVM. Trên container, PID ở host và PID trong namespace container có thể khác; không nên đoán một số PID dùng chung ở mọi namespace.

## 4. Thu thập tín hiệu bên ngoài JVM trước

Khi JVM gần như không phản hồi, số liệu từ **load balancer, monitoring, OS và DB** thường vẫn có thể truy cập. Thu snapshot:

- RPS, tỷ lệ 4xx/5xx, latency p50/p95/p99 theo node/route.
- Số backend healthy/unhealthy, connection/connect/read timeout và retry count tại proxy.
- CPU, RSS, memory limit, swap, GC pause rate và restart count.
- Tomcat Connector busy/active threads, connection count, request/error counters.
- JDBC pool active/idle/wait, DB latency, lock waits và số connection backend.
- Network connections, file descriptors và disk space/inodes.
- Thay đổi gần thời điểm lỗi: release WAR, JDK/Tomcat/config, cert, DB migration, autoscaling.

Đừng thu một screenshot dashboard không có time range, timezone, query và labels node. Cần lưu lại **metric name, thời điểm, node/instance, bước lấy mẫu và cấu hình truy vấn** để người khác tái tạo.

### 4.1. Kiểm tra URL từ phía ngoài

Ví dụ trên môi trường được phép:

~~~bash
# Ghi status và time, không chứa token/cookie nhạy cảm.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://app.example.test/catalog/health/ready
~~~

Không dùng `-k`/`--insecure` làm bằng chứng rằng TLS production đã đúng. Nếu health cần auth, dùng cơ chế secret được cấp phép và không đưa credential vào URL/log. Request qua LB **không** chứng minh một Tomcat cụ thể khỏe; nếu có thể, đối chiếu probe trực tiếp tới **backend private IP** từ monitoring network tin cậy.

## 5. OS snapshot: CPU, RAM, I/O và kết nối

Trên Linux, với PID đã xác thực:

~~~bash
# Chỉ là ví dụ lệnh quan sát; không tự động chạy trên production.
date -u '+%Y-%m-%dT%H:%M:%SZ'
uptime
free -m
vmstat 1 3
df -h
df -i

# Tóm tắt tình trạng Tomcat.
ps -p 18452 -o pid,user,lstart,etime,%cpu,%mem,rss,vsz,nlwp,stat,comm

# CPU theo OS thread. -b cho output dạng batch và -n 1 để không loop.
top -H -b -n 1 -p 18452

# Tổng quan socket TCP trên host, không phải chỉ Tomcat.
ss -s
~~~

Các lệnh này có tác động thấp tương đối, nhưng dữ liệu vẫn nhạy cảm với topology/hệ thống. Không chạy vòng lặp `top` hay `lsof` vô hạn trong incident. Nếu `top -H` cho thấy TID tiêu thụ CPU cao, đổi **decimal TID → hexadecimal nid** để tìm trong HotSpot thread dump:

~~~bash
# TID=18723 là ví dụ, không phải JVM PID.
printf '0x%x\n' 18723
~~~

Trong thread dump truyền thống có trường `nid=0x...`. **NID là OS/native thread ID**, không phải Java thread ID trong ứng dụng. Với virtual threads và các JDK mới, không phải mọi virtual thread đều có TID OS riêng; cách nối NID chỉ áp dụng tốt cho platform/carrier threads.

### 5.1. Khi nghi hết file descriptors

Triệu chứng: `Too many open files`, không accept socket mới, JDBC connect lỗi hoặc log file không mở được. Snapshot:

~~~bash
# Giới hạn FD cho PID; lệnh phụ thuộc quyền truy cập /proc.
cat /proc/18452/limits

# Chỉ đếm số FD, không in đường dẫn/file contents.
find /proc/18452/fd -maxdepth 1 -type l 2>/dev/null | wc -l
~~~

Lệnh `find` có thể báo lỗi quyền và chỉ phản ánh trạng thái tại thời điểm chạy. Đừng kết luận leak chỉ từ số FD cao: cần so với `Max open files`, baseline tải, tốc độ tăng và kết quả sau khi request bình thường giảm.

### 5.2. Khi disk/memory sát giới hạn

Ưu tiên **không tạo file dump lớn trên cùng filesystem** có nguy cơ đầy. Nếu disk không còn chỗ, có thể lưu snapshot nhỏ sang một volume bảo vệ khác, hoặc chỉ ghi metadata/monitoring tập trung. Thu bằng chứng phải không làm tăng thêm outage do log, heap dump hoặc artifact viết đầy đĩa.

## 6. Thread dump: bằng chứng dễ mất và hữu ích nhất

**Thread dump** thể hiện stack trace, trạng thái thread và thông tin lock tại một thời điểm. Nó đặc biệt quan trọng khi Tomcat treo, worker threads bận, request chậm hoặc nghi deadlock.

Đối với HotSpot JDK 17/21/25, `jcmd` là công cụ thường được dùng:

~~~bash
# 18452 là PID giả định; thay bằng JVM Tomcat đã xác minh.
# Ghi dump ra đường dẫn riêng có quyền đọc hạn chế.
jcmd 18452 Thread.print -l > thread-1.txt
sleep 5
jcmd 18452 Thread.print -l > thread-2.txt
sleep 5
jcmd 18452 Thread.print -l > thread-3.txt
~~~

Tại sao cần **2–3 lần cách nhau**? Một dump đơn có thể chụp thread đang chờ I/O bình thường. Nhiều dump cho phép phân biệt:

- Cùng stack và cùng lock lặp lại qua nhiều lần → nghi deadlock/blocking lâu.
- Cùng thread tiêu thụ CPU và stack quay trong một phương thức → nghi busy loop/CPU hotspot.
- Phần lớn Connector workers chờ DB pool → nghẽn downstream, không phải Tomcat Connector lỗi.
- Thread pool liên tục bận nhưng stack thay đổi nhanh → tải xử lý thật, cần đo capacity.

**Không phải mọi thread ở trạng thái `WAITING` hay `TIMED_WAITING` đều bị treo.** Thread trong executor/selector đang idle có thể chờ là bình thường; phải so với vai trò thread, throughput, busyCount và thời gian.

### 6.1. Tác động của Thread.print

JDK liệt kê tác động của `Thread.print` là mức **Medium**, phụ thuộc số thread. Ở JVM có hàng chục nghìn thread hoặc đang mất ổn định, nó có thể tốn thời gian đáng kể. Đừng để pipeline lặp dump liên tục không giới hạn; ưu tiên một lần snapshot và thêm lần sau nếu còn an toàn.

~~~bash
# Kiểm tra diagnostic commands/option thực sự hỗ trợ trên JDK đích.
jcmd 18452 help Thread.print
jcmd 18452 help GC.heap_info
~~~

Trong một số môi trường, attach bị vô hiệu hóa, chạy bằng JRE image không có `jcmd`, quyền OS không đủ hoặc container namespace không khớp. Ghi rõ `ATTACH_UNAVAILABLE` thay vì cố đổi quyền ngẫu nhiên khi incident đang diễn ra.

### 6.2. Dùng tín hiệu SIGQUIT trên Unix khi attach không được

Với HotSpot trên Unix/Linux, tín hiệu **SIGQUIT** thường yêu cầu JVM in thread dump ra stdout/stderr hiện tại:

~~~bash
# CHỈ KHI đã xác minh 18452 đúng là HotSpot JVM Tomcat.
kill -QUIT 18452
~~~

`kill -3` tương đương SIGQUIT trên hệ Unix tương ứng. Cần xác minh log destination của process (systemd journal, `catalina.out` hoặc container stdout) **trước** khi gửi, và nhận thức JVM/vendor hoặc signal handler có thể hành xử khác. Tuyệt đối **không nhầm** với `kill -9` (SIGKILL) hoặc `kill -TERM`: các tín hiệu này dừng process thay vì tạo thread dump theo cách trên.

### 6.3. Nếu Tomcat Manager có sẵn

Tomcat Manager text API có:

~~~text
/manager/text/threaddump
~~~

Nó có thể trả một JVM thread dump qua HTTP, phù hợp khi không thể attach qua shell nhưng Manager đã được cấp quyền. **Không mở Manager hoặc role `manager-script` ra Internet chỉ để điều tra**; dùng HTTPS, account tách biệt và mạng quản trị tin cậy. Endpoint này không thay thế chứng cứ OS CPU per thread, heap, socket, proxy logs.

## 7. Virtual threads trên JDK mới: tránh dump thiếu dữ liệu

Ứng dụng Java có thể dùng **virtual threads** (JDK 21+) bên cạnh platform threads; một số cấu hình executor/ứng dụng có hàng nghìn virtual threads. Lệnh `jcmd Thread.print` truyền thống không nhất thiết trình bày **tất cả unmounted virtual threads** như mong đợi.

Trên JDK 21, có:

~~~bash
# JVM sẽ ghi ra file ở namespace/filesystem mà JVM nhìn thấy.
jcmd 18452 Thread.dump_to_file -format=json /secure/evidence/vthreads.json
~~~

Theo tài liệu Java 21, `Thread.dump_to_file` có thể ghi thông tin platform và virtual threads ở dạng text/JSON, hữu ích để xem nhiều task bị chờ I/O. Tuy nhiên, kiểu dump này không có đầy đủ object addresses, lock/JNI/heap statistics như HotSpot traditional dump. Nếu nghi lock contention, nên giữ cả `Thread.print -l` và `Thread.dump_to_file` khi được phép.

**Đừng giả định file path của người chạy `jcmd` giống path mà target JVM nhìn thấy** khi target ở container: lệnh có thể chạy từ host nhưng file được JVM ghi trong mount namespace của container. Kiểm tra directory đã tồn tại, có quyền ghi và có chỗ trống trước khi dùng.

## 8. GC và heap: phân biệt dấu hiệu với hành động phá hiện trạng

Triệu chứng memory thường có ít nhất ba lớp:

| Lớp | Dấu hiệu | Bằng chứng ban đầu |
|---|---|---|
| Java heap | Old generation cao, GC liên tục, `OutOfMemoryError: Java heap space` | Heap used/committed/max, GC logs, allocation rate |
| Native/off-heap | RSS tăng dù heap ổn, direct buffer/native leak, metaspace/thread stacks | RSS, NMT nếu bật, metaspace, số thread/FD |
| Container/cgroup/OS | Bị OOMKilled dù JVM chưa kịp ghi OOME | Memory limit, cgroup OOM events, kernel/pod event |

**RSS cao không nhất thiết heap leak**; heap used thấp không chứng minh process không thể bị OOMKilled. Trong môi trường container, memory limit còn bao gồm native memory, thread stacks, direct buffers và một số chi phí khác.

### 8.1. Lệnh JVM tương đối nhẹ để lấy dấu hiệu

~~~bash
# Tên lệnh/impact tùy JDK/vendor và số thread/heap.
jcmd 18452 VM.uptime
jcmd 18452 VM.version
jcmd 18452 GC.heap_info

# jstat báo sử dụng GC qua các mẫu, nếu JDK có công cụ này.
jstat -gcutil 18452 1000 3
~~~

`GC.heap_info` và `jstat` có thể cho biết heap/GC đang tiến triển thế nào; chúng không thay thế heap analysis. Không coi một snapshot heap 80% là leak: xem xu hướng **sau GC**, tỷ lệ allocation, throughput, pause và tải.

### 8.2. Native Memory Tracking có điều kiện khởi động

`jcmd 18452 VM.native_memory summary` chỉ cung cấp dữ liệu hữu ích nếu JVM đã được khởi động với **Native Memory Tracking** phù hợp, ví dụ `-XX:NativeMemoryTracking=summary` hoặc `detail`. Không thể tự bật mức NMT lúc process đang gặp lỗi rồi giả định có lịch sử đầy đủ trước đó.

~~~bash
# Chỉ chạy khi NMT đã bật và có quyền; output có thể nhạy cảm.
jcmd 18452 VM.native_memory summary
~~~

NMT chỉ mô tả các loại allocation mà nó theo dõi; không tự phản ánh mọi native memory allocation của các thư viện bên thứ ba. So sánh NMT với RSS và số liệu OS, không dùng như bằng chứng duy nhất.

## 9. Heap dump và histogram: không nằm trong checklist mặc định

Một heap dump HPROF có thể chứa **mật khẩu, token, cookie, thông tin cá nhân, nội dung request/session và dữ liệu nghiệp vụ**. Nó cũng có thể lớn tương đương kích thước heap, gây I/O nặng và **pause** đáng kể; một số lệnh có thể yêu cầu full GC.

Trên HotSpot, ví dụ:

~~~bash
# MINH HỌA lệnh TÁC ĐỘNG CAO.
# Không chạy khi chưa được phê duyệt, xác nhận disk/PII/downtime.
jcmd 18452 GC.heap_dump /secure/evidence/tomcat-before-restart.hprof

# Heap histogram cũng có thể ảnh hưởng hiệu năng/GC.
jcmd 18452 GC.class_histogram
~~~

Theo hướng dẫn `jcmd`, `GC.heap_dump` có impact cao và thông thường yêu cầu full GC trừ khi dùng tùy chọn được tài liệu hóa như `-all`, nhưng `-all` cũng thay đổi đối tượng được ghi vào dump. Không tự thêm `-all` như “cờ tăng tốc không có tác dụng phụ”. Đọc `jcmd <pid> help GC.heap_dump` cho JDK thực tế rồi cân nhắc với chuyên gia JVM/incident commander.

### 9.1. Khi nào mới cân nhắc heap dump?

- OOM/retained memory nghiêm trọng có khả năng tái hiện thấp.
- Đã drain node hoặc còn capacity để chấp nhận pause/I/O và downtime.
- Có đủ dung lượng trên volume riêng; không để dump làm đầy filesystem chứa log/database.
- Có nơi lưu mã hóa, ACL, retention và người có thẩm quyền phân tích.
- Đã đánh giá việc thu thập có thể làm sự cố nặng hơn không.

Trong đa số incident 502/504 do DB/ThreadPool, **thread dumps + JMX + proxy/DB metrics** hữu ích và an toàn hơn heap dump lập tức.

### 9.2. Không kích hoạt full GC tùy tiện

Tomcat Manager có `/manager/text/findleaks` để tìm dấu hiệu classloader leak sau stop/redeploy, nhưng tài liệu cảnh báo lệnh này **có thể kích hoạt full GC**. Không dùng nó như lệnh chẩn đoán “nhẹ” trước restart; đặc biệt tránh trên node đang chịu latency nghiêm trọng.

## 10. Java Flight Recorder: chụp recording đã có

**Java Flight Recorder (JFR)** có thể cung cấp sự kiện GC, CPU profiling, thread scheduling, lock contention, allocation và exception theo cấu hình recording. Nếu JVM đã có recording đang chạy trước incident, lưu lại dữ liệu có sẵn **trước restart**:

~~~bash
# Xem các recording hiện có, không tạo mới.
jcmd 18452 JFR.check

# Chỉ khi có recording đang chạy, path ghi hợp lệ và được phê duyệt.
jcmd 18452 JFR.dump filename=/secure/evidence/tomcat-incident.jfr
~~~

Theo tài liệu JDK 21, `JFR.dump` ghi dữ liệu từ recording đang chạy ra file và **không tự dừng recording đó**. Không nhầm với `JFR.stop`. Một snapshot JFR có thể rất hữu ích cho incident xuất hiện trước khi bắt đầu điều tra, trong khi bật recording mới sau khi lỗi xảy ra chỉ ghi **từ thời điểm mới**.

JFR có chi phí không bằng 0; nếu chưa có recording, chỉ bật mới với cấu hình, giới hạn size/duration, CPU/memory và phê duyệt rõ ràng. Kiểm tra `jcmd <pid> help JFR.dump` trên phiên bản JDK thực tế. File JFR cũng có thể chứa class names, stack traces, thông tin thread và dữ liệu nhạy cảm, phải bảo vệ như incident artifact.

## 11. Các số liệu sống trong Tomcat qua JMX

Tomcat cung cấp nhiều MBean hữu ích khi JVM vẫn đáp ứng. Tên ObjectName/domain có thể thay đổi theo Host/Connector/name, nên hãy **liệt kê MBean trên instance thật** thay vì hardcode một ObjectName rồi tin rằng đó là mọi Connector.

| Nhóm MBean/JMX | Ví dụ chỉ số | Câu hỏi vận hành |
|---|---|---|
| `Catalina:type=ThreadPool,*` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `connectionCount` tùy Connector | Worker có bão hòa hay không? |
| `Catalina:type=GlobalRequestProcessor,*` | `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent` | Node còn xử lý request? Tỷ lệ lỗi mới? |
| `Catalina:type=Manager,*` | `activeSessions`, session expired/created | Session tăng đột biến hay gần timeout? |
| JVM `Memory`/`GarbageCollector` | Heap/non-heap, collection count/time | GC pause tăng? Memory sau GC ra sao? |
| JDBC DataSource factory | Active/idle/waiters, borrow failures tùy pool | DB pool cạn hay leak connection? |
| Executor/Tomcat Connector | Queue, threads, active requests tùy implementation | Nút thắt ở worker, queue hay downstream? |

MBean request counters thường **tích lũy từ khi process start**. Chênh lệch giữa hai mẫu cùng JVM mới có ý nghĩa để tính rate. Không dùng một giá trị `errorCount=10000` để nói “10.000 errors trong phút vừa rồi” nếu chưa có timestamp và counter delta. Sau restart, reset counter là bình thường; monitoring phải nhận biết process identity.

### 11.1. Tomcat Manager status khi không có JMX client

Nếu ứng dụng Manager đã được triển khai và được phép sử dụng, có endpoint:

~~~text
https://admin.internal.example.test/manager/status?JSON=true
https://admin.internal.example.test/manager/status/all?JSON=true
~~~

Quyền `manager-status` phù hợp cho nhu cầu chỉ quan sát. Endpoint có thể cung cấp JVM/Connector details, không phải tất cả số liệu ứng dụng/JDBC. **Không** mở Manager ra Internet công khai, không cấp `manager-script`/`manager-jmx` nếu chỉ cần status và không đặt mật khẩu vào URL/shell history.

### 11.2. Snapshot theo nhịp là quan trọng

Nếu có thể, lấy một mẫu khi sự cố đang xảy ra và một mẫu vài giây sau, cùng labels node/JVM. Ví dụ `currentThreadsBusy=200/200` lặp lại, trong khi throughput giảm, củng cố giả thuyết thread pool bị chặn; nếu busy giảm và RPS tăng, diễn biến có thể là burst ngắn. So sánh với baseline lúc khỏe và dữ liệu proxy/DB, không kết luận root cause chỉ từ một chỉ số.

## 12. Bảo toàn logs trước khi chúng bị rotate hoặc mất

Tập trung vào **khung thời gian** trước alert, trong alert và ngay sau hành động phục hồi. Các nguồn:

| Nguồn | Gợi ý tìm | Dữ liệu |
|---|---|---|
| Catalina/JULI | `$CATALINA_BASE/logs/catalina.*.log`, `localhost.*.log` | Startup, Context failures, stack traces |
| AccessLogValve | `*_access_log.*` hoặc đường dẫn trong cấu hình Valve | URL path, method, status, latency, client IP |
| Console/systemd | `journalctl -u <unit>` | Stderr/stdout, JVM errors, signal/thread dump |
| JVM GC log | Output `-Xlog:gc*` nếu đã bật | GC pauses, allocation/heap history |
| JVM fatal/OOM artifacts | `hs_err_pid*.log`/heap dump nếu đã được tạo | VM crash, OOME, native failure |
| Reverse proxy/LB | Edge access/error logs và traces | 502/503/504, upstream node, timeout/retry |
| Database/JDBC pool | DB logs, connection wait, query/lock timings | Tình trạng downstream |
| Orchestrator/OS | Pod events, cgroup OOM, kernel/syslog | OOMKilled, eviction, restart reason |

**Không chỉ copy file “mới nhất”**: access/GC log có thể đã xoay sang file khác trong giờ incident. Thu cả metadata về đường dẫn, thời gian cập nhật, timezone, retention và nguồn lưu trữ. Nếu volume ephemeral, copy đến nơi an toàn trước khi pod/container bị thay thế.

### 12.1. Access log giúp xác định lớp lỗi

Đối chiếu theo request/correlation ID khi có:

~~~text
Client -> LB -> Tomcat Connector -> Servlet -> DB
          |         |                 |
        504      200? timeout      query blocked?
~~~

Nếu LB trả 504 nhưng Tomcat access log vẫn ghi 200 sau vài chục giây, có thể response đến quá muộn so với proxy timeout; điều này khác lỗi Tomcat trả 500 sớm. Nếu LB có 502 nhưng Tomcat không có access log tương ứng, kiểm tra TCP/TLS/AJP/connect/HTTP parser hoặc logging scope trước khi quy lỗi cho Servlet.

### 12.2. Các đơn vị thời gian phải nhất quán

`AccessLogValve` token `%D` dùng **mili giây trên Tomcat 9** nhưng **micro giây trên Tomcat 10.1/11**. Với Tomcat 10.1/11 có thể dùng `%{ms}T` để ghi rõ milliseconds. Đừng so trực tiếp “duration=100000” từ Tomcat 11 với “duration=100” từ Tomcat 9 khi thực tế cả hai là 100 ms.

Timestamps của proxy, Tomcat, JVM và DB phải được chuẩn hóa timezone/clock skew. Dùng UTC khi lập timeline, giữ timestamp gốc trong bản ghi nguồn để có thể audit.

## 13. Container và Kubernetes: bằng chứng dễ biến mất hơn

Một container Tomcat có thể bị orchestrator thay thế trước khi người vận hành attach được JVM. Trong Kubernetes, Pod mới thường có UID khác; `kubectl logs --previous` chỉ đọc log của **container instance trước trong Pod đang được truy vấn** nếu còn tồn tại, không phải kho lịch sử vĩnh viễn của mọi Pod bị xóa.

Ví dụ minh họa từ máy có `kubectl` được cấp quyền:

~~~bash
# Thay namespace/pod/container đúng thực tế.
kubectl -n prod get pod catalog-abc123 -o wide
kubectl -n prod describe pod catalog-abc123

# Chụp log container hiện tại với timestamps, trong cửa sổ ngắn.
kubectl -n prod logs catalog-abc123 -c tomcat \
  --timestamps --since=30m

# Nếu container đã restart TRONG CÙNG POD và log trước còn:
kubectl -n prod logs catalog-abc123 -c tomcat \
  --previous --timestamps

# Xem nguyên nhân restart/last termination trong Pod status.
kubectl -n prod get pod catalog-abc123 -o json
~~~

Các lệnh chỉ để học; chỉ chạy ở cluster bạn được ủy quyền, bảo vệ output vì Pod metadata/log có thể chứa internal endpoints, secret references hoặc dữ liệu người dùng. `kubectl describe` hiển thị sự kiện scheduling, probe failures, OOMKilled hoặc eviction tùy quyền/retention. **Không đồng nhất** một exit code 137 với OOMKilled trong mọi trường hợp; xác minh `lastState.terminated.reason`, cgroup/kernel records và lịch sử orchestration.

### 13.1. Thứ tự thu thập khi Pod còn sống

1. Ghi Pod name **và UID**, container ID, image digest, node name, restart count và start time.
2. Xuất logs/metrics ra kho tập trung hoặc một nơi bền vững có quyền phù hợp.
3. Nếu cần JVM snapshot, chạy `jcmd` **trong đúng process namespace** hoặc cơ chế debug được cluster cho phép; path output phải nằm trên volume có thể lấy ra.
4. Chỉ sau đó mới thực hiện drain/rolling replacement theo runbook.

Không tự động `kubectl delete pod`, `rollout restart` hoặc tăng replicas chỉ vì cần “xử lý nhanh” nếu chưa hiểu tác động session, readiness và DB. Khi cả cluster đang lỗi vì DB, restart mọi Pod có thể tạo connection storm và làm tình hình tệ hơn.

### 13.2. systemd và host-based Tomcat

Trên VM dùng systemd, log của process cũ có thể còn trong journal nếu retention cho phép:

~~~bash
# Chỉ là ví dụ khi unit thực tế có tên tomcat.
journalctl -u tomcat --since '2026-11-28 09:30:00 UTC' \
  --until '2026-11-28 10:30:00 UTC' --no-pager
~~~

Không đưa toàn bộ `journalctl` hoặc thông tin system properties lên ticket công khai. Kiểm tra `catalina.out` có thực sự tồn tại không: Java chạy dưới systemd/Windows/container không nhất thiết dùng file này.

## 14. Runbook nhanh: snapshot ít tác động trên Linux

Script sau chỉ **đọc/ghi bằng chứng** cho một PID do người vận hành đã xác minh. Nó **không restart, không kill, không heap dump và không full GC**. Đây là mẫu để điều chỉnh/test trên staging, không phải phần mềm forensic tổng quát:

~~~bash
#!/usr/bin/env bash
set -u
umask 077

# Cách gọi lab: ./capture-tomcat.sh <verified-jvm-pid> <restricted-dir>
# Ví dụ: ./capture-tomcat.sh 18452 /var/tmp/tomcat-incidents
PID="${1:-}"
ROOT="${2:-}"

case "$PID" in
  ''|*[!0-9]*)
    echo "Cần PID số nguyên của JVM Tomcat đã được xác minh" >&2
    exit 2 ;;
esac

if [ -z "$ROOT" ] || ! kill -0 "$PID" 2>/dev/null; then
  echo "Cần ROOT có quyền ghi và PID còn sống/có quyền truy cập" >&2
  exit 2
fi

UTC="$(date -u '+%Y%m%dT%H%M%SZ')"
OUT="${ROOT%/}/tomcat-${PID}-${UTC}"
mkdir -p -- "$OUT" || exit 1

date -u '+capture_utc=%Y-%m-%dT%H:%M:%SZ' > "$OUT/manifest.txt"
printf 'pid=%s\n' "$PID" >> "$OUT/manifest.txt"
hostname >> "$OUT/manifest.txt"

ps -p "$PID" \
  -o pid,ppid,user,lstart,etime,%cpu,%mem,rss,nlwp,stat,comm \
  > "$OUT/process.txt" 2>&1
uptime > "$OUT/uptime.txt" 2>&1
free -m > "$OUT/memory.txt" 2>&1
df -h > "$OUT/disk.txt" 2>&1
df -i > "$OUT/inodes.txt" 2>&1
ss -s > "$OUT/socket-summary.txt" 2>&1

if command -v jcmd >/dev/null 2>&1; then
  jcmd "$PID" VM.uptime > "$OUT/jvm-uptime.txt" 2>&1
  jcmd "$PID" GC.heap_info > "$OUT/heap-info.txt" 2>&1
  for n in 1 2; do
    date -u '+dump_utc=%Y-%m-%dT%H:%M:%SZ' \
      > "$OUT/thread-${n}.txt"
    jcmd "$PID" Thread.print -l >> "$OUT/thread-${n}.txt" 2>&1
    [ "$n" -eq 1 ] && sleep 5
  done
else
  echo 'jcmd unavailable' > "$OUT/jcmd-unavailable.txt"
fi

printf 'Evidence directory: %s\n' "$OUT"
~~~

Trong môi trường có namespace/container khác, ví dụ path output phải được điều chỉnh. Script có thể thất bại một phần (tool thiếu, process đã dừng hoặc attach không có quyền); **không tuyên bố PASS chỉ vì directory tồn tại**. Kiểm tra từng file có dữ liệu hợp lệ và có timestamp, sau đó thêm manifest cho những snapshot từ monitoring/proxy/DB.

### 14.1. Script cố ý **không** làm gì?

- Không tự tìm JVM theo tên mơ hồ vì có nguy cơ attach nhầm.
- Không đọc `/proc/PID/environ`, password, cookie, heap dump hoặc tất cả Java system properties.
- Không chạy `GC.run`, `findleaks`, `kill -9`, `systemctl restart`, `kubectl delete pod`.
- Không tự copy toàn bộ `CATALINA_BASE` hoặc config chứa secrets.
- Không tự gửi artifact lên hệ thống ngoài được bảo vệ kém.

Những việc bổ sung cần được quyết định theo mức tác động và quyền vận hành.

## 15. Chẩn đoán CPU 100% trước restart

Giả sử Tomcat A dùng CPU cao và p99 tăng:

1. Chụp CPU của **process** và CPU theo **OS thread** bằng `top -H`; xác nhận không phải DB/proxy/host khác dùng CPU.
2. Lấy 2–3 HotSpot thread dumps trong khoảng ngắn.
3. Map OS TID (decimal) từ `top -H` sang `nid=0x...` (hex) trong dump; kiểm tra stack của thread CPU nóng.
4. Đối chiếu request/URL/correlation IDs tại cùng thời điểm; phân biệt CPU thật trong ứng dụng với GC/JIT/native.
5. Nếu có JFR đang chạy, dump recording để xem samples/GC/lock contention.
6. Kiểm tra biến cố mới: rollout, data skew, request flood, dead loop, JSON serialization lớn, log formatting tốn CPU.

**Ví dụ giả thuyết khác nhau:**

| Bằng chứng | Giả thuyết | Bước kiểm tra tiếp |
|---|---|---|
| Một worker thread luôn RUNNABLE ở cùng đoạn code | Busy loop/thuật toán nặng | CPU profile, code path, dữ liệu đầu vào |
| Các thread GC/VM hoạt động nhiều, pause tăng | Memory pressure/GC thrashing | GC log, heap after GC, allocation rate |
| Nhiều worker blocked trên cùng monitor | Lock contention | Lock owner, stack của thread giữ lock |
| CPU host cao nhưng Tomcat process không cao | Nguyên nhân ngoài Tomcat | Node-level processes, CPU throttling, noisy neighbor |

`RUNNABLE` không chứng minh thread đang dùng 100% CPU; nó có thể đang ở native/socket operation. Cần OS CPU sampling và nhiều thread dumps.

## 16. Chẩn đoán 502/503/504 và request bị treo

Khi proxy báo lỗi:

- **502**: thường liên quan backend connection reset, invalid response, TLS/protocol mismatch hoặc upstream failure.
- **503**: thường là không còn backend khỏe hoặc không có capacity, nhưng cũng có thể do ứng dụng chủ động trả.
- **504**: proxy timeout chờ upstream; chưa đủ kết luận Tomcat “treo”.

Thứ tự lấy bằng chứng:

1. Proxy access/error logs: upstream name/IP, connect time, response time, retries và nguyên nhân 502/503/504.
2. Tomcat access log cùng request ID/URL, kết quả status, duration và timestamp.
3. Tomcat JMX: `currentThreadsBusy/maxThreads`, active connections, request count increments.
4. Thread dumps: worker chờ DB, HTTP client, lock hay handler đang tính toán.
5. DB/service metrics: pool waiters, query locks, downstream timeouts và circuit breaker trạng thái.
6. OS sockets/FD, file descriptors và TCP backlog khi nghi accept/connect failure.

Nếu access log không có request tương ứng, **không** kết luận request chưa tới máy: request có thể bị reject trước Servlet/Context hoặc log scope không đúng, hoặc proxy không hề kết nối được. Ghép bằng chứng theo từng hop.

### 16.1. Tránh “tăng maxThreads rồi restart”

Tomcat có nhiều giới hạn khác nhau: `maxThreads`, `maxConnections`, `acceptCount`, executor, async requests và JDBC pool. Nếu 200 worker đều chờ connection từ DataSource `maxTotal=20`, nâng maxThreads có thể làm hàng chờ dài hơn chứ không sửa DB bottleneck.

Khi thấy busyCount đạt trần, chụp stacks và pool metrics **trước** khi chỉnh threads. Giữ nguyên hiện trạng đến lúc có bằng chứng, trừ khi cần thay đổi khẩn cấp để khôi phục dịch vụ.

## 17. Chẩn đoán OOM, crash và memory leak

Các trường hợp cần tách:

| Triệu chứng | Bằng chứng cần giữ | Sai lầm phổ biến |
|---|---|---|
| `OutOfMemoryError: Java heap space` | GC log, heap usage trend, HPROF nếu đã có/được phê duyệt | Restart xong không phân tích retained objects |
| `OutOfMemoryError: Metaspace` | Classloader stats, redeploy history, metaspace usage | Chỉ tăng `-Xmx` |
| `unable to create native thread` | `nlwp`, native memory/limits, thread dumps, OS process limits | Tăng heap dù bottleneck là threads/native |
| Container `OOMKilled` | Pod lastState/events, memory cgroup, RSS, GC/heap trend | Kết luận chắc chắn heap leak |
| HotSpot fatal error/crash | `hs_err_pid*.log`, core dump nếu policy cho phép, JVM/native versions | Xóa crash file khi làm sạch máy |
| GC pause kéo dài | `-Xlog:gc*`, heap after GC, allocation rate | Gọi `GC.run` để “giải phóng RAM” |

Nếu process đã chết, **không thể thu thread dump của JVM cũ** bằng `jcmd`. Tập trung vào artifacts đã được tạo trước khi chết, log collector, kernel/cgroup events và JFR/metrics lưu ngoài. Có thể cần tái hiện trong staging hoặc cấu hình thêm GC logs, OOME dump và continuous JFR cho lần tới — nhưng không được giả vờ đã chụp được hiện trạng cũ.

### 17.1. Khi nghi classloader leak sau redeploy

Tomcat reload/redeploy nhiều lần có thể để lại classes/threads/timers/JDBC drivers do WAR cũ sở hữu nếu ứng dụng không cleanup. Tìm dấu hiệu: Metaspace tăng qua các lần deploy, thread name cũ còn xuất hiện, JMX resources không được gỡ hoặc log cảnh báo memory leak. Đừng mặc định `Manager findleaks` là bằng chứng nhẹ vì nó có thể kích hoạt GC. Ưu tiên so sánh classloader counts/GC trend và thu HPROF chỉ khi tác động được chấp thuận.

## 18. Bảo vệ bằng chứng và chain of custody

Ngay cả một thread dump “chỉ có stack” cũng có thể chứa tên method, URL, file path, SQL hoặc thông tin object gián tiếp. Heap dump và cấu hình runtime còn nhạy cảm hơn nhiều.

### 18.1. Bắt buộc kiểm soát

- **Vị trí:** ghi vào thư mục ngoài web root, ngoài `$CATALINA_BASE/webapps`, tránh volume ephemeral nếu cần giữ sau restart.
- **Quyền:** chỉ người được ủy quyền; trên Unix dùng `umask 077` và quyền directory/file phù hợp.
- **Mã hóa:** mã hóa khi lưu và truyền theo quy định; không upload HPROF/log trực tiếp lên ticket/chat công khai.
- **Giới hạn:** chỉ lấy khung thời gian liên quan, ưu tiên field ít chứa PII; không thu secrets không cần thiết.
- **Định danh:** ghi timestamp UTC, hostname, PID/process start, Tomcat/JDK version, file source và người thực hiện.
- **Integrity:** tạo checksum SHA-256 để biết file có thay đổi giữa các lần bàn giao.
- **Retention:** xác định ai được đọc, lưu tới khi nào và quy trình xóa; file incident không tự được “miễn” chính sách dữ liệu.

Ví dụ sau khi đã tập hợp những file hợp lệ trong một thư mục được bảo vệ:

~~~bash
# Chạy ở thư mục bằng chứng đã xác minh, không phải thư mục dữ liệu bất kỳ.
cd /secure/evidence/incident-123
sha256sum *.txt *.jfr > SHA256SUMS
~~~

Ví dụ giả định có cả file `*.txt` và `*.jfr`; nếu một nhóm file không tồn tại, shell có thể báo lỗi. Trong thực tế, chọn danh sách file có thật và ghi manifest kiểm tra được. Không cố dùng checksum như chữ ký bảo đảm nguồn gốc nếu chưa có thủ tục chain-of-custody/audit.

### 18.2. Không ghi credential vào diagnostic output

Hạn chế:

- `jcmd VM.command_line` và `VM.system_properties` nếu chưa kiểm duyệt: có thể chứa `-Dpassword=...`.
- `/proc/PID/environ`, kube secret material, raw HTTP `Authorization`/`Cookie`.
- Chạy command với password trực tiếp qua CLI khiến lộ qua process listing/shell history.
- Heap dumps/JFR/traces chuyển vào thư mục cho phép mọi user đọc.

Nếu nghi security incident, tham khảo đội an ninh trước khi redaction/copy: đôi khi cần **giữ bản gốc có ACL** và cung cấp một bản đã redacted để cộng tác, kèm checksum/biên bản đầy đủ.

## 19. Checklist ngay trước khi ra quyết định restart

| Bước | Đã có / Nếu không có | Ghi chú |
|---|---|---|
| 1. Incident timestamp UTC, mức ảnh hưởng và người quyết định | Có hoặc ghi “không thể lấy” | Phục vụ audit |
| 2. Node/Host/Pod UID, JVM PID và start time | Xác nhận chính xác | Tránh attach nhầm |
| 3. Tomcat/JDK/WAR version và thay đổi gần nhất | Từ inventory/release | Không đọc toàn bộ secrets |
| 4. Proxy/LB status, error/latency trends, backend health | Snapshot đã lưu | Không chỉ nhìn trạng thái sau restart |
| 5. OS CPU/RSS/disk/FD/socket/cgroup | Snapshot tối thiểu | Phân biệt host với JVM |
| 6. Tomcat Connector/JMX, DB pool, session metrics | Snapshot nếu khả dụng | Ghi tên MBean/time sample |
| 7. Một hoặc nhiều thread dumps | Có, hoặc attach unavailable | Bảo vệ dữ liệu |
| 8. GC/heap trend, JFR có sẵn | Có nếu an toàn | Không bắt buộc heap dump |
| 9. Tomcat/access/GC/proxy/DB/kernel logs | Truy xuất được | Chú ý rotated/previous logs |
| 10. Artifact path, quyền đọc, dung lượng và checksum | Được kiểm tra | Không để trên volume sắp bị xóa |
| 11. Kế hoạch drain, session/failover, rollback | Được phê duyệt | Tránh restart đồng loạt |
| 12. Ai theo dõi metrics và health sau restart | Rõ owner | Không báo resolved chỉ vì process up |

**Bỏ qua các bước nặng khi cần khôi phục khẩn cấp**, nhưng ghi rõ chúng bị bỏ qua và lý do. Sự minh bạch này giúp phân tích nguyên nhân sau incident thay vì suy đoán từ dữ liệu không tồn tại.

## 20. Sau restart: xác minh và so sánh, không đóng ticket quá sớm

Khi restart đã được phê duyệt, theo dõi ngay:

1. JVM PID/process start time hoặc Pod UID/container ID mới.
2. Tomcat Connector có bind port, startup logs không lỗi nghiêm trọng.
3. Context/WAR đúng phiên bản, JNDI/DB pool/SSL keystore sẵn sàng.
4. Readiness, liveness và smoke tests của các luồng nghiệp vụ quan trọng.
5. Error rate/latency/RPS ở proxy và từng backend; session/login/failover.
6. GC/RSS/native/heap mới so với baseline, nhất là sau warm-up và tải trở lại.
7. Worker busy, connection count, DB pool waiters, retry count và external dependencies.
8. Kế hoạch xử lý root cause, tài liệu sự cố và cải thiện alerting/snapshot.

Khi counters `requestCount`/`errorCount` bị reset sau restart, **không tính delta xuyên qua hai JVM khác nhau**. Với memory leak, biểu đồ RAM giảm sau restart là điều dự kiến, không chứng minh leak đã được khắc phục. Cần theo dõi ít nhất qua chu kỳ tải/release liên quan và so với dữ liệu pre-restart.

### 20.1. Mẫu báo cáo ngắn sau phục hồi

~~~text
Incident: INC-EXAMPLE-001
Service: catalog / Tomcat nodeA
Detected UTC: 2026-11-28T10:12:31Z
Pre-restart PID: 18452
Tomcat/JDK/WAR: 11.x / JDK 21 / catalog-build-42
Impact: p99 high, proxy 504 increasing
Before: 2 thread dumps, GC/JMX, proxy+Tomcat logs captured
Evidence directory: restricted incident storage; checksum verified
Hypothesis: Tomcat workers waiting for DB connections
Recovery action: node drained and restarted by approved operator
After: new PID, readiness passes, proxy errors drop
Not proved: root cause; pool/DB investigation still open
Follow-up: analyze stacks + DB lock/query/pool metrics, define fix
~~~

Mẫu này phân biệt **triệu chứng/quan sát**, **giả thuyết** và **điều đã chứng minh**. Đừng biến việc “sau restart thì hết lỗi” thành bằng chứng khẳng định một class hoặc subsystem cụ thể có lỗi.

## 21. Bài thực hành trong lab

Thực hành trên Tomcat lab/staging, không làm gián đoạn production:

1. Chạy một WAR có endpoint `/health/ready` và một endpoint mô phỏng wait/blocking có **timeout hữu hạn**, không tạo vòng lặp vô hạn.
2. Bật access log, GC logs và Tomcat/JMX metrics phù hợp; chuẩn bị monitoring/proxy lab.
3. Ghi phiên bản Tomcat/JDK, PID, start time, môi trường và baseline lúc khỏe.
4. Tạo tải hợp lý để vài worker chờ downstream giả lập; quan sát error/latency và busy threads.
5. Lấy `top -H`, `jcmd Thread.print -l` hai lần cách nhau, `GC.heap_info` và các metrics pool.
6. Nếu dùng virtual threads trên JDK 21+, thử `Thread.dump_to_file -format=json` và ghi nhận khác biệt với dump truyền thống.
7. Nếu JFR đã bật trong lab, dùng `JFR.check` và `JFR.dump`, không tạo heap dump nặng trừ khi đã có bài tập riêng.
8. Thu access log và application log, ghép bằng correlation ID an toàn; chuẩn hóa timestamps UTC.
9. Ghi checksum, quyền đọc và đường dẫn evidence; xác nhận file nằm ngoài webapp directory.
10. Thực hiện restart có kiểm soát **trong lab**, ghi PID mới và so sánh JMX counters/threads/GC.
11. Viết bản incident report, nêu rõ bằng chứng nào đã mất sau restart và những giả thuyết chưa được kiểm chứng.
12. Xóa artifacts lab theo retention; không đưa heap/thread/log nhạy cảm vào repository.

### Tiêu chí hoàn thành

- Có ít nhất hai thread dumps và nhận xét **có/không** stack lặp lại, không chỉ đếm dòng.
- Có timeline trước–sau với UTC, PID/Pod identity và release version.
- Có dấu hiệu từ Tomcat/JVM và ít nhất một hệ thống phía ngoài (proxy hoặc DB).
- Có phân biệt lệnh chẩn đoán ít tác động với heap dump/full GC.
- Có chính sách bảo vệ file và ghi rõ giới hạn của bằng chứng.
- Có kết luận sơ bộ **dựa trên quan sát**, không khẳng định nguyên nhân chưa chứng minh.

## 22. Những nhầm lẫn cần tránh

- **“Restart hết lỗi nghĩa là đã fix.”** Sai: có thể chỉ làm mất state gây lỗi tạm thời.
- **“Phải heap dump trước mọi restart.”** Sai: dump có impact cao, PII và nguy cơ đầy disk; không phải checklist mặc định.
- **“Một thread dump RUNNABLE chứng minh CPU loop.”** Sai: phải đối chiếu OS CPU và nhiều mẫu.
- **“WAITING là deadlock.”** Sai: thread idle trong executor/selector chờ là bình thường.
- **“RSS tăng nghĩa là Java heap leak.”** Sai: còn native/direct buffer, thread stacks và cgroup usage.
- **“JDK 21 Thread.print luôn hiển thị mọi virtual thread.”** Sai: nên cân nhắc `Thread.dump_to_file` cho virtual threads.
- **“Attach không được thì có thể kill -9 để lấy dump.”** Sai: SIGKILL dừng process và không tự tạo thread dump.
- **“Manager findleaks không tốn tài nguyên.”** Sai: có thể kích hoạt full GC.
- **“kubectl logs --previous luôn lấy được logs sau khi Pod bị xóa.”** Sai: phụ thuộc container instance/Pod và retention.
- **“Counter requestCount sau restart nối tiếp được counter cũ.”** Sai: reset theo đời JVM.
- **“Không thấy access log tức request chưa tới Tomcat.”** Chưa chắc: scope Valve, parsing/Connector, buffering/rotation có thể ảnh hưởng.
- **“Chỉ backup log Tomcat là đủ.”** Sai: proxy/DB/OS/cgroup/JMX bổ sung nguyên nhân có thể nằm ngoài Servlet.
- **“Dump đã lưu thì có thể gửi qua ticket công khai.”** Sai: file có thể chứa credentials/PII và dữ liệu nội bộ.

## 23. Checklist production ngắn gọn

- [ ] Có runbook phân cấp mức thu thập A/B/C và điều kiện dừng để khôi phục dịch vụ.
- [ ] Incident timestamp chuẩn UTC, node/PID/start time/Pod UID và artifact release được ghi.
- [ ] Có dữ liệu pre-restart của proxy, Tomcat, JVM, DB và hệ thống lưu trữ/OS theo mức phù hợp.
- [ ] Ít nhất một thread dump trước khi JVM chết nếu attach khả thi và an toàn.
- [ ] Có nhiều dumps/OS thread CPU khi nghi deadlock hoặc CPU hotspot và còn thời gian.
- [ ] Không gọi `GC.run`, `GC.heap_dump` hoặc `Manager findleaks` theo mặc định.
- [ ] JFR recording đang chạy được kiểm tra/dump đúng quyền; không tự dừng recording ngoài kế hoạch.
- [ ] Không giả định NMT bật sẵn; chỉ dùng `VM.native_memory` khi có dữ liệu đáng tin.
- [ ] Các lệnh ghi dữ liệu ra nơi bền vững với đủ dung lượng, tránh web root và volume sẽ bị xóa.
- [ ] Đã ghi rõ sự khác biệt giữa Tomcat 9/10.1/11 và JDK diagnostic commands khi dùng.
- [ ] Log không chứa cookie/token/Authorization raw trong nơi chia sẻ ngoài kiểm soát.
- [ ] Kubernetes previous logs/Pod events hoặc systemd journal được lưu nếu phù hợp.
- [ ] Có checksum/manifest, permission, mã hóa và retention cho evidence.
- [ ] Restart có drain/readiness/rollback; không restart toàn fleet khi chưa đánh giá dependency chung.
- [ ] Sau restart, xác minh đúng WAR/Context, JVM PID mới, health, session và SLO.
- [ ] Không tính counter delta qua restart và không tuyên bố root cause chỉ vì latency giảm.
- [ ] Incident report ghi rõ giả thuyết, bằng chứng, thiếu sót và owner khắc phục.

## 24. Tổng kết

- **Bằng chứng trước restart thường có giá trị cao hơn screenshot khi JVM đã khỏe lại**, vì trạng thái thread, connection, lock, heap và counters có thể biến mất sau khi process được thay.
- Không hy sinh khả năng phục hồi chỉ để chạy chẩn đoán nặng; dùng chiến lược **snapshot tối thiểu trước, chuyên sâu khi đã cô lập node**.
- Thread dumps, OS CPU/RSS/FD, GC/JFR đang chạy, Tomcat JMX và proxy/DB logs thường đủ để hình thành giả thuyết đầu tiên.
- Heap dump, histogram và full GC là các hành động cần quyết định riêng theo impact, storage, PII và quyền phê duyệt.
- Với Kubernetes, PID/container/Pod identity, logs `--previous` và OOMKilled evidence phải được bảo toàn trước khi đối tượng cũ biến mất.
- Bảo vệ bằng chứng như dữ liệu nhạy cảm; giữ UTC timeline, provenance, checksum, ACL, mã hóa và retention.
- Sau restart, so sánh cùng metric trên **đời JVM mới** và tiếp tục tìm root cause thay vì chỉ đánh dấu hệ thống đã xanh.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App How-To: Status, Thread Dump, Find Leaks](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — The Valve Component: AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [JDK 21 — jcmd Command Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [JDK 21 — Diagnostic Tools and Troubleshooting](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [JDK 21 — Virtual Threads and Thread Dumps](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Kubernetes — kubectl logs Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)

Một quy trình “thu thập bằng chứng trước khi khởi động lại” tốt không cố ghi mọi thứ. Nó giúp đội vận hành **giữ những dấu vết có thể biến mất, không tạo thêm gián đoạn, bảo vệ dữ liệu và có đủ cơ sở để sửa nguyên nhân**, thay vì lặp đi lặp lại thao tác restart Tomcat khi sự cố tái xuất hiện.
