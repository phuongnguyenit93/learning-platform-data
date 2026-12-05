# Quan sát ứng dụng bằng JConsole qua kết nối được kiểm soát

## 1. JConsole dùng để làm gì?

JConsole là công cụ giám sát JVM bằng giao diện đồ họa, dựa trên Java Management Extensions (JMX). Công cụ cho phép quan sát bộ nhớ, garbage collection (GC), thread, class loading, thông tin JVM và các platform MBean trong tiến trình đang chạy.

JConsole được cung cấp từ JDK 5 và vẫn có trong các JDK hiện đại dưới dạng công cụ JDK. Nó hữu ích khi cần kiểm tra nhanh một JVM, xem xu hướng bộ nhớ, tìm thread bị block hoặc deadlock, và đọc thuộc tính MBean trong lúc điều tra sự cố.

JConsole không phải hệ thống thu thập metric dài hạn. Nó không thay thế dashboard, alerting, Java Flight Recorder (JFR), heap dump hoặc quy trình quản lý production. Đây là công cụ tương tác; người vận hành phải kiểm soát quyền kết nối và tránh gọi nhầm thao tác quản trị có tác động tới ứng dụng.

Trong module `JAVA_VERSION_JAVA5`, bài học tập trung vào cách mở JConsole ở máy local và qua JMX remote được bảo vệ. Sau bài học, bạn có thể:

1. Khởi chạy JConsole từ JDK và chọn đúng JVM.
2. Phân biệt local attach với remote JMX connection.
3. Đọc các tab Overview, Memory, Threads, Classes, VM và MBeans.
4. Nhận diện dấu hiệu bất thường về heap, GC, thread và class loading.
5. Bật remote management bằng cổng được kiểm soát.
6. Bảo vệ JMX bằng authentication, TLS, quyền read-only và network restriction.
7. Tránh thao tác MBean gây ảnh hưởng ngoài ý muốn.
8. Kết hợp JConsole với JFR, jcmd và hệ thống giám sát tập trung.

## 2. JConsole lấy dữ liệu từ JMX

JMX cung cấp MBean đại diện cho thông tin và thao tác quản lý. JVM đăng ký các platform MXBean như:

- `java.lang:type=Memory`: heap và non-heap usage.
- `java.lang:type=MemoryPool,name=...`: từng memory pool.
- `java.lang:type=GarbageCollector,name=...`: thông tin collector.
- `java.lang:type=Threading`: số thread và thao tác quan sát thread.
- `java.lang:type=ClassLoading`: số class đã nạp và đã bỏ nạp.
- `java.lang:type=Runtime`: thông tin runtime và JVM.
- `java.lang:type=OperatingSystem`: thông tin hệ điều hành do JVM cung cấp.

JConsole kết nối tới MBeanServer của tiến trình đích rồi hiển thị thuộc tính, notification và operation mà MBean công bố. Những gì nhìn thấy phụ thuộc JDK, JVM vendor, provider và quyền của tài khoản kết nối.

Một số MBean là platform MBean chuẩn; thư viện hoặc ứng dụng có thể đăng ký thêm application MBean. Không giả định mọi ứng dụng có cùng danh sách MBean hoặc cùng tên thuộc tính.

## 3. Khởi chạy JConsole

JConsole là công cụ thuộc JDK. Mở terminal hoặc Command Prompt từ JDK có công cụ quản lý:

```text
jconsole
```

Trên Windows, executable thường nằm trong thư mục `bin` của JDK dưới tên `jconsole.exe`. Trên Linux/macOS, lệnh thường là `jconsole` trong thư mục `bin`.

Có thể mở giao diện rồi chọn một tiến trình local trong danh sách, hoặc truyền PID trực tiếp:

```text
jconsole 12345
```

Thay `12345` bằng PID thực tế của JVM cần kiểm tra. Nên dùng JConsole từ JDK tương thích với JVM mục tiêu khi có thể, đặc biệt khi cần đọc MBean hoặc thông tin riêng theo phiên bản.

Nếu máy chỉ có runtime image không chứa công cụ JConsole, cài đặt JDK phù hợp trên máy vận hành. Không đưa JConsole vào classpath ứng dụng chỉ để giám sát.

## 4. Kết nối local bằng Attach

Kết nối local cho phép JConsole attach tới JVM trên cùng máy mà không cần mở cổng JMX remote. Trong nhiều cấu hình JDK, JConsole dùng cơ chế Attach để kết nối tới tiến trình local và kích hoạt hoặc sử dụng local management agent.

Quy trình:

1. Chạy JConsole dưới cùng tài khoản hệ điều hành với tiến trình JVM mục tiêu, hoặc tài khoản có quyền attach được cho phép.
2. Mở danh sách Local Process.
3. Chọn đúng PID và thông tin ứng dụng.
4. Xác nhận kết nối.
5. Mở các tab để quan sát dữ liệu.

Một số điều kiện có thể ngăn local attach:

- JVM được khởi chạy với cơ chế tắt Attach, ví dụ `-XX:+DisableAttachMechanism`.
- Tiến trình thuộc user khác và quyền hệ điều hành không cho phép attach.
- JVM nằm trong container hoặc namespace khác khiến tiến trình không hiển thị từ host.
- Runtime tối giản hoặc môi trường triển khai không cung cấp attach mechanism.
- Chính sách bảo mật của máy chủ hạn chế thao tác attach.

Không chạy JConsole bằng quyền quản trị/root rộng hơn chỉ để vượt qua kiểm soát truy cập. Hãy dùng tài khoản vận hành được cấp quyền phù hợp hoặc chọn phương thức remote JMX đã bảo vệ.

## 5. Kết nối remote qua JMX

JConsole có thể kết nối tới JMX agent của JVM trên máy khác. Trong hộp kết nối Remote Process, nhập host và cổng JMX, ví dụ:

```text
app-node-01.example.net:9010
```

Tên host phải phân giải và có thể truy cập từ máy vận hành. JMX remote của JDK thường dùng RMI, do đó kết nối có thể liên quan tới cả registry port và RMI connector port. Chỉ mở đúng các cổng đã cấu hình và được firewall cho phép.

Nếu JMX agent chưa được bật khi JVM khởi động, remote connection sẽ không hoạt động. Cấu hình agent phải được thực hiện trong cấu hình startup của tiến trình hoặc theo quy trình quản trị đã được phê duyệt. Không tự mở một cổng JMX không xác thực trên production chỉ để JConsole kết nối được.

## 6. Cấu hình remote management với cổng cố định

Với JDK hiện đại, remote JMX agent có thể được bật bằng system properties khi khởi động JVM. Ví dụ minh họa dùng hai cổng cố định để tránh RMI connector chọn cổng động:

```text
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9011
-Djava.rmi.server.hostname=jmx-app-01.example.net
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/etc/java/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/java/jmxremote.access
```

Ý nghĩa:

- `com.sun.management.jmxremote.port`: cổng RMI registry của management agent.
- `com.sun.management.jmxremote.rmi.port`: cổng RMI connector server được export.
- `java.rmi.server.hostname`: địa chỉ mà RMI stub quảng bá cho client; phải là địa chỉ có thể truy cập từ máy vận hành.
- `com.sun.management.jmxremote.authenticate`: yêu cầu xác thực.
- `com.sun.management.jmxremote.ssl`: bật TLS cho kết nối JMX remote.
- `com.sun.management.jmxremote.password.file`: file thông tin đăng nhập.
- `com.sun.management.jmxremote.access.file`: file phân quyền role.

Cổng 9010 và 9011 chỉ là ví dụ. Chọn cổng theo quy hoạch mạng, tránh xung đột và chỉ cho phép nguồn quản trị đã xác định. Nếu môi trường dùng NAT, container hoặc load balancer, phải kiểm tra địa chỉ RMI được quảng bá và mapping của cả hai cổng.

Không copy nguyên ví dụ vào production mà bỏ qua việc tạo credential, certificate, ACL và firewall tương ứng.

## 7. Bảo vệ JMX remote bằng authentication và TLS

JMX remote cho phép đọc dữ liệu runtime và, tùy quyền, gọi operation trên MBean. Vì vậy, cổng JMX phải được xem là giao diện quản trị nhạy cảm.

Chính sách tối thiểu:

- Bật authentication; không dùng cấu hình unauthenticated.
- Bật TLS và xác minh certificate phía server.
- Dùng credential riêng cho từng môi trường hoặc nhóm vận hành.
- Giới hạn network access bằng firewall, private management network hoặc VPN.
- Không công khai cổng JMX ra Internet.
- Chỉ cấp quyền cần thiết cho từng role.
- Quản lý rotation và thu hồi credential.
- Theo dõi kết nối và thao tác quản trị.

TLS bảo vệ kênh truyền; authentication xác định tài khoản kết nối; access file giới hạn quyền. Ba lớp này bổ sung cho nhau và không thay thế network restriction.

Khi dùng TLS, máy chạy JConsole phải tin cậy certificate chain của JMX server. Cấu hình truststore/keystore theo chính sách JSSE của tổ chức và kiểm tra identity của endpoint. Không tắt xác minh certificate để xử lý nhanh lỗi kết nối.

## 8. Password file và access file

JMX remote agent có thể dùng password file và access file để xác thực, phân quyền. Đây là cơ chế quản trị của JDK; phải bảo vệ file như secret.

Ví dụ nội dung minh họa của access file:

```text
monitorRole readonly
operatorRole readwrite
```

`readonly` phù hợp cho tài khoản chỉ cần quan sát. `readwrite` cho phép các thao tác quản trị rộng hơn và chỉ nên cấp cho người vận hành có nhiệm vụ cụ thể.

Password file chứa username/password theo định dạng JMX agent yêu cầu. Không commit file này vào source control, không đưa credential thật vào tài liệu hoặc log. Trên hệ Unix, giới hạn quyền đọc file cho user chạy JVM; trên Windows, dùng ACL để chỉ tài khoản dịch vụ và quản trị viên được phép đọc.

Một số JDK từ chối password file có quyền truy cập quá rộng. Đây là kiểm tra bảo vệ secret, không nên vô hiệu hóa để khắc phục tạm thời. Hãy sửa permission theo hướng dẫn của JDK.

Không dùng cùng credential cho nhiều dịch vụ hoặc nhiều môi trường. Nếu tổ chức có hệ thống quản lý secret và danh tính tập trung, tích hợp theo phương thức được nền tảng JMX hỗ trợ và vẫn giữ nguyên nguyên tắc least privilege.

## 9. Chọn tài khoản read-only

JConsole hiển thị cả dữ liệu quan sát và các operation có thể thay đổi trạng thái JVM. Người chỉ theo dõi nên dùng role `readonly` nếu cơ chế xác thực của JMX agent được cấu hình bằng access file.

Tài khoản read-only giúp giảm nguy cơ thao tác nhầm như thay đổi thuộc tính có thể ghi hoặc gọi operation quản trị. Tuy nhiên, thông tin quan sát vẫn có thể nhạy cảm: system properties, arguments, classpath, tên thread, MBean application và thông tin môi trường có thể tiết lộ chi tiết triển khai.

Vì vậy:

- Chỉ cấp truy cập cho người có nhu cầu vận hành.
- Không chia sẻ ảnh chụp JConsole chứa secret hoặc thông tin nội bộ ra ngoài.
- Không cho phép remote JMX read-only từ mạng không tin cậy.
- Rà soát MBean tùy chỉnh để không công bố credential hoặc dữ liệu cá nhân qua attribute.
- Tách tài khoản quan sát khỏi tài khoản có quyền điều khiển.

Read-only không có nghĩa dữ liệu không nhạy cảm; nó chỉ giới hạn thao tác thay đổi qua JMX.

## 10. Tab Overview

Tab Overview cung cấp cái nhìn nhanh về trạng thái JVM, thường hiển thị các biểu đồ hoặc số liệu tổng quan như heap usage, thread, class và CPU tùy phiên bản JConsole/JVM.

Dùng tab này để xác định hướng điều tra:

- Heap usage có tăng liên tục hay dao động theo chu kỳ GC?
- Thread count có tăng bất thường?
- Loaded classes có tăng đều không?
- CPU usage có tăng kéo dài không?
- Thời gian hoạt động JVM có phù hợp với mốc triển khai hoặc restart?

Overview là điểm bắt đầu, không phải kết luận. Nếu heap tăng, chuyển sang Memory và GC. Nếu thread tăng, chuyển sang Threads. Nếu class count tăng, kiểm tra Classes và classloader. Nếu CPU cao, cần JFR hoặc profiling để tìm phương thức tiêu tốn CPU.

Không so sánh hai biểu đồ nếu khoảng thời gian lấy mẫu, workload hoặc JVM configuration khác nhau.

## 11. Tab Memory

Tab Memory hiển thị bộ nhớ heap/non-heap và hoạt động GC theo thời gian. Tên biểu đồ và nhóm memory pool có thể khác theo collector và JVM.

Khi quan sát:

1. Xem heap used thay đổi trong lúc tải bình thường.
2. Nhận diện các đợt giảm sau GC.
3. Xem mức heap sau GC có tăng dần qua nhiều chu kỳ không.
4. So sánh heap với non-heap nếu JConsole hiển thị.
5. Kiểm tra pool hoặc metric cụ thể qua MBeans khi cần.

Heap used tăng rồi giảm sau GC có thể là hành vi bình thường. Nếu mức sau GC tăng đều trong khi workload tương đương, điều tra object sống lâu, cache hoặc retention bằng JFR/heap dump.

Một số phiên bản JConsole có thao tác yêu cầu GC. Chỉ dùng khi có mục đích chẩn đoán và hiểu ảnh hưởng pause/latency; không bấm lặp lại để giữ biểu đồ ở mức thấp và không dùng thao tác này như cách chữa memory leak.

## 12. Tab Threads

Tab Threads cho phép xem số thread, chọn thread và quan sát stack trace tại thời điểm lấy mẫu. JConsole có thể hỗ trợ phát hiện deadlock dựa trên thông tin thread management của JVM.

Các dấu hiệu cần xem:

- Thread count tăng liên tục mà không giảm.
- Nhiều thread ở trạng thái BLOCKED trên cùng lock.
- Thread chờ I/O hoặc condition lâu hơn dự kiến.
- Một nhóm thread có stack trace giống nhau và không tiến triển.
- Deadlock được công cụ phát hiện.

Stack trace là snapshot, không phải toàn bộ lịch sử hành vi. Một thread ở WAITING có thể đang hoạt động đúng theo thiết kế, ví dụ chờ queue hoặc condition. Cần đối chiếu tên thread, trạng thái, lock owner, request và nhiều lần lấy mẫu.

Khi phát hiện deadlock, lưu stack trace và điều tra thứ tự lấy lock. Không chỉ restart JVM rồi kết luận vấn đề đã được giải quyết; cần tìm nguyên nhân trong code hoặc dependency.

## 13. Tab Classes

Tab Classes cung cấp số liệu về class loading, chẳng hạn số class hiện đang được nạp, tổng số đã nạp và số đã bỏ nạp, tùy phiên bản.

Theo dõi class count có thể giúp phát hiện:

- Ứng dụng tạo class động liên tục.
- Classloader bị giữ lại khiến class không được unload.
- Hot redeploy tạo nhiều classloader còn sống.
- Framework hoặc proxy generator tạo số class lớn hơn dự kiến.

Số class tăng không tự động chứng minh memory leak. Hãy đối chiếu với số lần deploy, tải ứng dụng, class generation và Metaspace usage. Nếu nghi classloader leak, dùng heap dump hoặc JFR để xem đường tham chiếu giữ classloader.

## 14. Tab VM

Tab VM hiển thị thông tin runtime và cấu hình tiến trình, có thể gồm VM name/vendor/version, uptime, arguments, classpath và system properties.

Tab này hữu ích khi so sánh môi trường:

- JDK vendor và phiên bản có đúng với kế hoạch triển khai không?
- JVM arguments có chứa heap limit hoặc GC option mong đợi không?
- Uptime có khớp với thời điểm restart?
- Classpath và system properties có đúng cấu hình?

Thông tin ở đây có thể chứa đường dẫn nội bộ, tên service, token hoặc giá trị cấu hình nhạy cảm do ứng dụng đặt vào system properties. Không chia sẻ screenshot hoặc export dữ liệu mà chưa rà soát secret.

Không thay đổi JVM arguments của tiến trình đang chạy bằng cách sửa file cấu hình rồi kỳ vọng JConsole tự áp dụng. Phần lớn startup options chỉ có hiệu lực khi khởi động lại; việc thay đổi runtime chỉ khả dụng với các MBean/operation được thiết kế cho mục đích đó.

## 15. Tab MBeans

Tab MBeans cho phép duyệt MBean domain, xem attribute, notification và operation. Đây là khu vực mạnh nhưng cũng cần thận trọng nhất vì một số operation có thể tác động trực tiếp tới JVM hoặc ứng dụng.

Cách sử dụng an toàn:

1. Bắt đầu từ platform MBean chuẩn.
2. Đọc attribute trước khi gọi operation.
3. Kiểm tra mô tả, kiểu dữ liệu và quyền của operation.
4. Chỉ gọi thao tác khi runbook cho phép và có người chịu trách nhiệm.
5. Dùng tài khoản read-only cho quan sát thông thường.
6. Không thay đổi thuộc tính tùy tiện trong giờ cao điểm.

MBean application có thể công bố trạng thái cache, queue, connection pool hoặc health. Hãy kiểm tra định nghĩa MBean và semantics của attribute; tên thuộc tính giống nhau không bảo đảm ý nghĩa giống nhau giữa các ứng dụng.

Không nhập giá trị hoặc gọi operation chỉ để thử. Một thao tác có thể xóa cache, thay đổi log level, kích hoạt maintenance hoặc thực hiện hành động nghiệp vụ.

## 16. Đọc heap và non-heap đúng cách

JConsole trình bày dữ liệu từ các management bean, vì vậy cần hiểu các trường cơ bản:

| Trường | Ý nghĩa |
| --- | --- |
| Used | Bộ nhớ đang được JVM báo cáo là sử dụng |
| Committed | Bộ nhớ JVM đã cam kết có thể sử dụng |
| Max | Giới hạn tối đa nếu runtime xác định |
| Init | Mức ban đầu được yêu cầu nếu xác định |

`max` có thể không xác định. Không tính tỷ lệ used/max nếu max không hợp lệ. `committed` không phải lượng object còn sống; `used` cũng có thể bao gồm object chưa được GC thu hồi.

Non-heap không đại diện cho toàn bộ native memory. Direct buffer, thread stack và native library có thể cần công cụ khác. Nếu RSS/container memory tăng trong khi heap ổn định, mở rộng điều tra bằng BufferPoolMXBean, Native Memory Tracking và metric hệ điều hành.

## 17. Theo dõi GC và xu hướng bộ nhớ

JConsole có thể hiển thị hoạt động GC qua biểu đồ Memory và các MBean liên quan. Khi điều tra, quan tâm xu hướng và tương quan:

- Tần suất collection tăng có thể do allocation rate hoặc heap pressure tăng.
- Thời gian collection tăng có thể ảnh hưởng latency.
- Heap used sau GC tăng dần có thể cho thấy dữ liệu sống tăng.
- Heap committed tăng có thể là JVM mở rộng vùng phục vụ tải.
- Một collector có thể hoạt động đồng thời nên không cộng số liệu thời gian một cách máy móc.

Dùng JConsole để nhận diện dấu hiệu ban đầu. Với phân tích allocation, pause phase và nguyên nhân GC, JFR hoặc GC log được cấu hình phù hợp cung cấp dữ liệu chi tiết hơn.

Không ép GC nhiều lần để xác định xu hướng. Thao tác yêu cầu GC có thể làm thay đổi workload và tạo pause không cần thiết.

## 18. Theo dõi CPU và thread mà không kết luận vội

CPU usage trên Overview là tín hiệu tổng quan, không chỉ ra ngay method nào tiêu tốn CPU. Nếu CPU cao:

1. Kiểm tra tải request và số thread.
2. Xem stack trace của các thread đang chạy.
3. Lấy nhiều snapshot cách nhau một khoảng ngắn để tìm stack lặp lại.
4. Dùng JFR hoặc profiler để phân tích hot method.
5. Đối chiếu lock contention và GC activity.

Một thread RUNNABLE không nhất thiết đang sử dụng CPU liên tục; nó có thể đang thực hiện native call hoặc ở trạng thái runtime khác. Cần dùng thread CPU time nếu platform hỗ trợ và công cụ profiling phù hợp.

JConsole không phải sampling profiler chuyên sâu. Không suy luận method nóng chỉ từ một stack trace hoặc một snapshot.

## 19. Kết nối JConsole trong môi trường container

Trong môi trường container, local attach từ host có thể không nhìn thấy JVM do PID namespace, user namespace, filesystem hoặc attach socket khác nhau. Một số image runtime tối giản cũng không chứa công cụ JConsole.

Các lựa chọn vận hành:

- Chạy JConsole trong môi trường quản trị có JDK và cùng namespace phù hợp.
- Dùng remote JMX qua management network đã bảo vệ.
- Dùng agent/collector được nền tảng hỗ trợ để thu thập metric.
- Dùng JFR hoặc công cụ chẩn đoán được phép trong container.

Nếu remote JMX đi qua port mapping, cấu hình RMI advertised hostname và cả registry/connector port cho đúng đường mạng. Không mở port rộng ra mọi interface nếu chỉ cần một mạng quản trị.

Không cài JDK hoặc mở cổng quản trị trực tiếp trong production container chỉ để tiện thao tác nếu chính sách nền tảng yêu cầu công cụ chạy từ môi trường quản trị riêng.

## 20. Lỗi kết nối thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy local process | Khác user, attach bị tắt hoặc namespace khác | Kiểm tra PID, quyền và cấu hình Attach |
| Remote connection refused | Agent chưa bật, sai host/port hoặc firewall | Kiểm tra JVM startup properties và network path |
| Kết nối registry được nhưng RMI thất bại | RMI connector port động hoặc advertised host sai | Cấu hình connector port cố định và hostname có thể truy cập |
| Authentication failed | Credential sai hoặc password file không hợp lệ | Kiểm tra account, file và permission |
| TLS handshake failed | Truststore, certificate, protocol hoặc hostname không khớp | Kiểm tra chain, endpoint identity và TLS policy |
| Không đọc được MBean | Role thiếu quyền hoặc MBean không công bố attribute | Dùng role phù hợp và kiểm tra MBean contract |
| Dữ liệu không cập nhật | Polling interval, agent hoặc provider có vấn đề | Kiểm tra connection và chu kỳ refresh |

Không tắt authentication hoặc TLS để thử cho kết nối chạy. Nếu cần khoanh vùng lỗi, dùng môi trường thử nghiệm cô lập và khôi phục chính sách bảo mật trước khi vận hành thật.

## 21. JConsole, JFR, jcmd và monitoring platform

Các công cụ này bổ sung nhau:

| Công cụ | Mục đích chính | Cách dùng phù hợp |
| --- | --- | --- |
| JConsole | Quan sát JMX tương tác | Điều tra nhanh một JVM đang chạy |
| JFR | Ghi nhận sự kiện runtime theo thời gian | Phân tích allocation, GC, thread và latency |
| jcmd | Chạy lệnh chẩn đoán JVM | Thu thập thread dump, heap info và JFR control |
| Monitoring platform | Lưu time series, dashboard và alert | Giám sát liên tục nhiều instance |
| Heap analyzer | Phân tích object graph | Tìm retained object và đường tham chiếu |

JConsole hữu ích để xem trạng thái trực tiếp và duyệt MBean. Khi cần điều tra sâu, lưu JFR recording hoặc heap dump theo runbook và bảo vệ dữ liệu thu được. Khi cần cảnh báo dài hạn, dùng monitoring platform thay vì giữ JConsole mở như một hệ thống giám sát.

## 22. Quy trình điều tra ví dụ

Giả sử dịch vụ có độ trễ tăng và người vận hành nghi bộ nhớ:

1. Mở JConsole tới đúng PID hoặc remote endpoint đã được bảo vệ.
2. Xác nhận VM name, version, uptime và cấu hình JVM ở tab VM.
3. Quan sát Overview để xem heap, thread, class và CPU.
4. Mở Memory để xem heap usage và GC activity qua một khoảng thời gian.
5. Kiểm tra heap sau GC có tăng dần hay không.
6. Mở Threads để xem thread count, stack và deadlock.
7. Mở Classes nếu class count hoặc Metaspace có xu hướng tăng.
8. Duyệt MBeans ở chế độ đọc để lấy pool/GC/application metrics.
9. Ghi lại thời điểm, workload, JVM version và dấu hiệu.
10. Nếu có dấu hiệu bất thường, dùng JFR, jcmd hoặc heap dump theo quy trình chẩn đoán.

Không bấm Perform GC hoặc gọi operation tùy tiện trong lúc thu thập baseline. Giữ nguyên trạng thái để số liệu phản ánh hoạt động tự nhiên của ứng dụng.

## 23. Bảo vệ dữ liệu và an toàn vận hành

JConsole có thể hiển thị system properties, VM arguments, classpath, tên thread, MBean attribute và thông tin application. Một số dữ liệu có thể chứa secret hoặc thông tin hạ tầng.

Thực hành an toàn:

- Dùng tài khoản quản trị riêng và role read-only khi chỉ giám sát.
- Không chia sẻ credential trong command history, screenshot hoặc tài liệu.
- Không đưa password thật vào file cấu hình được commit.
- Giới hạn thời gian và nguồn truy cập remote JMX.
- Dùng TLS với certificate được xác minh.
- Rà soát MBean custom để tránh lộ secret.
- Bảo vệ JFR recording và heap dump vì chúng có thể chứa dữ liệu nhạy cảm.
- Ghi nhận người thực hiện thao tác quản trị và thời điểm.

Không bật remote JMX trên interface công khai với authentication bị tắt. Cổng JMX cho phép quan sát và có thể điều khiển JVM, nên phải quản lý như một management endpoint.

## 24. Bài tập tự đánh giá

### Bài 1. JConsole và JMX

JConsole lấy thông tin quản lý JVM thông qua cơ chế nào?

**Đáp án:** JConsole kết nối tới MBeanServer qua JMX và đọc platform/application MBean.

### Bài 2. Local attach

Vì sao JConsole có thể không nhìn thấy một JVM local?

**Đáp án:** Khác tài khoản hệ điều hành, Attach bị tắt, PID namespace/container khác hoặc runtime không hỗ trợ attach.

### Bài 3. Remote ports

Vì sao cấu hình registry port mà không kiểm soát RMI connector port có thể gây lỗi kết nối qua firewall?

**Đáp án:** RMI connector có thể export trên cổng khác, thường được cấp động nếu không cố định. Firewall phải cho phép đường kết nối thực tế.

### Bài 4. Read-only

Vì sao nên dùng role readonly cho giám sát thông thường?

**Đáp án:** Giảm nguy cơ gọi operation hoặc thay đổi attribute có tác động tới JVM/ứng dụng.

### Bài 5. Memory

Heap used tăng rồi giảm sau GC có luôn là memory leak không?

**Đáp án:** Không. Đây có thể là allocation bình thường; cần xem xu hướng sau GC và profiling.

### Bài 6. Threads

Một thread WAITING có đồng nghĩa ứng dụng bị treo không?

**Đáp án:** Không. Nó có thể đang chờ queue, condition hoặc tín hiệu theo thiết kế. Cần xem stack và trạng thái nhiều thread.

### Bài 7. MBeans

Vì sao không nên thử gọi mọi operation nhìn thấy trong tab MBeans?

**Đáp án:** Operation có thể thay đổi trạng thái, xóa cache, thay đổi cấu hình hoặc gây tác động nghiệp vụ.

### Bài 8. Công cụ

Khi cần tìm allocation hot spot chi tiết, nên dùng gì ngoài JConsole?

**Đáp án:** JFR hoặc profiler phù hợp; JConsole chỉ cung cấp quan sát JMX tổng quan.

## 25. Checklist production

1. JConsole có được lấy từ JDK phù hợp với runtime mục tiêu không?
2. Local attach có chạy bằng tài khoản được cấp quyền đúng không?
3. Remote JMX chỉ bật khi có nhu cầu vận hành đã xác định không?
4. Registry port và RMI connector port có được cố định và firewall đúng không?
5. RMI advertised hostname có thể truy cập từ management network không?
6. Authentication và TLS có được bật không?
7. Certificate chain và hostname của JMX endpoint có được xác minh không?
8. Password file/credential có được bảo vệ bằng permission hoặc ACL phù hợp không?
9. Tài khoản quan sát có role readonly không?
10. JMX remote có bị giới hạn khỏi Internet và mạng không tin cậy không?
11. Tab VM và MBeans có được xem như dữ liệu có thể nhạy cảm không?
12. Người vận hành có hiểu tác động của operation trước khi gọi không?
13. Memory, Threads, Classes và Overview có được diễn giải theo xu hướng không?
14. Có lưu metric dài hạn bằng monitoring platform không?
15. Có dùng JFR/jcmd/heap dump khi cần điều tra sâu không?
16. Heap dump và JFR recording có được bảo vệ không?
17. Container/PID namespace và port mapping có được kiểm tra không?
18. Quy trình có ghi lại thời điểm, phiên bản JVM và nguyên nhân điều tra không?

## 26. Tài liệu tham khảo

- [Java SE 26 JConsole Guide](https://docs.oracle.com/en/java/javase/26/management/using-jconsole.html): khởi chạy, kết nối local/remote và sử dụng các tab JConsole.
- [Java SE 26 Monitoring and Management Guide](https://docs.oracle.com/en/java/javase/26/management/): kiến trúc monitoring/management và platform MXBean.
- [Java SE 26 JMX Technology Overview](https://docs.oracle.com/en/java/javase/26/management/java-management-extensions-jmx-technology-overview.html): MBeanServer, JMX connector và quản lý JVM.
- [Java SE 26 Monitoring and Management Using JMX Technology](https://docs.oracle.com/en/java/javase/26/management/monitoring-and-management-using-jmx-technology.html): cấu hình management agent và remote management.
- [Java SE 26 JMX Remote API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/remote/package-summary.html): kết nối JMX remote.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/): phân tích sự kiện runtime khi cần điều tra sâu.

**Ghi nhớ:** JConsole là giao diện tương tác đọc JMX MBean để quan sát bộ nhớ, GC, thread, class và runtime. Local attach cần quyền trên cùng máy; remote JMX cần agent, cổng RMI được kiểm soát, authentication, TLS và quyền tối thiểu. Dùng JConsole để định hướng điều tra, còn metric dài hạn, profiling và chẩn đoán sâu nên giao cho monitoring platform, JFR và công cụ phù hợp.
