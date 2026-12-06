# Quyền attach, nạp agent và thay đổi chính sách theo JDK

## 1. Mục tiêu và phạm vi

Attach cho phép một công cụ bên ngoài kết nối tới JVM đang chạy để thực hiện các thao tác chẩn đoán hoặc quản trị. Java agent và native JVMTI agent có thể quan sát, đo đạc hoặc thay đổi hành vi runtime. Những khả năng này rất hữu ích cho profiler, APM, debugger, công cụ kiểm thử và hệ thống vận hành, nhưng cũng tạo ra một ranh giới đặc quyền quan trọng.

Bài học này giúp trả lời:
- Attach API và công cụ như jcmd hoạt động ở phạm vi nào?
- Java agent khác native JVMTI agent ra sao?
- Nên nạp agent lúc JVM khởi động hay attach vào process đang chạy?
- JDK thay đổi cảnh báo và chính sách dynamic agent loading như thế nào?
- Khi nào dùng DisableAttachMechanism và khi nào chỉ cần hạn chế dynamic agent?
- Các khác biệt về module system, Security Manager và OS/container permissions ảnh hưởng thế nào?
- Làm sao kiểm thử compatibility và bảo vệ JVM khỏi agent hoặc attach client không được phép?

Phạm vi là JVM runtime và quy trình triển khai. Attach và agent loading cần được xem là năng lực có quyền cao vì agent được chạy bên trong process ứng dụng và có thể quan sát hoặc tác động tới dữ liệu đang xử lý.

## 2. Phân biệt attach, Java agent và native JVMTI agent

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Cơ chế | Vai trò | Ví dụ |
|---|---|---|
| Attach | Kết nối tới JVM đang chạy để gửi diagnostic command hoặc yêu cầu nạp agent | jcmd, Attach API, profiler attach |
| Java instrumentation agent | Mã Java nhận đối tượng Instrumentation để quan sát hoặc biến đổi class bytecode | APM, coverage, tracing, mocking |
| Native JVMTI agent | Thư viện native dùng JVM Tool Interface để nhận event và truy cập khả năng serviceability | Native profiler, debugger, runtime tooling |

Attach là kênh điều khiển/kết nối. Agent là thành phần được nạp vào JVM. Một agent có thể được nạp khi startup hoặc được nạp động thông qua attach nếu runtime và policy cho phép.

Không phải mọi lệnh attach đều nạp agent. jcmd có thể yêu cầu thread dump, xem flags hoặc bắt đầu JFR mà không cần nạp Java agent. Ngược lại, agent khởi động cùng JVM qua -javaagent không cần một client attach sau khi process đã chạy.

## 3. Attach API và vòng đời kết nối

Attach API thuộc module jdk.attach trong các JDK modular. API thường dùng là com.sun.tools.attach.VirtualMachine.

Một luồng thao tác khái quát:

1. Xác định PID của JVM mục tiêu.
2. Gọi VirtualMachine.attach(pid).
3. Gửi diagnostic operation hoặc yêu cầu load agent.
4. Đọc kết quả/exception và ghi audit.
5. Gọi detach() trong mọi trường hợp để giải phóng kết nối.

Ví dụ minh họa:

~~~java
import com.sun.tools.attach.VirtualMachine;

public final class AttachAgentExample {
    public static void main(String[] args) throws Exception {
        String pid = args[0];
        String agentPath = args[1];

        VirtualMachine vm = VirtualMachine.attach(pid);
        try {
            vm.loadAgent(agentPath, "mode=observe");
        } finally {
            vm.detach();
        }
    }
}
~~~

Trong ứng dụng modular, cần module jdk.attach có mặt và được resolve. Khi biên dịch/chạy công cụ trên JDK đầy đủ, có thể cần:

~~~bash
javac --add-modules jdk.attach AttachAgentExample.java
java --add-modules jdk.attach AttachAgentExample <pid> /opt/agents/observe-agent.jar
~~~

Cú pháp cụ thể phụ thuộc cách đóng gói công cụ. Runtime image tạo bằng jlink có thể không chứa module jdk.attach hoặc các công cụ chẩn đoán; kiểm tra module list của image thay vì giả định mọi JRE đều có Attach API.

## 4. Công cụ chẩn đoán sử dụng attach

Một số công cụ JDK sử dụng attach để giao tiếp với JVM đang chạy:

~~~bash
jcmd -l
jcmd <pid> help
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> Thread.print -l
~~~

Có thể yêu cầu JFR recording:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure/incident.jfr
~~~

Các lệnh này cần JVM còn sống, PID đúng và attach mechanism hoạt động. Danh sách diagnostic command phụ thuộc JDK/vendor. Một số lệnh có tác động lớn hoặc tạo artifact nhạy cảm; cần kiểm tra help và quyền vận hành trước khi chạy.

Attach access cũng có thể làm lộ command line, system properties, thread names, stack traces hoặc runtime configuration. Không đưa secret vào JVM properties chỉ vì chỉ operator mới có thể chạy jcmd.

## 5. Attach là ranh giới tin cậy cục bộ

Attach thường là cơ chế local, không tự động là remote management protocol như JMX. Tuy vậy, local không đồng nghĩa an toàn.

Khả năng attach phụ thuộc:
- OS user/group và quyền truy cập process.
- PID namespace và process visibility.
- Filesystem/temp directory và quyền tạo socket.
- Attach mechanism có bị disable không.
- JDK vendor/version và cơ chế triển khai.
- Container runtime, security profile và quyền host.
- Policy của hệ điều hành như ptrace restrictions hoặc process isolation.

Trên nhiều HotSpot Unix, attach listener dùng socket trong thư mục tạm với tên có PID, thường thấy dạng .java_pid<PID>. Chi tiết đường dẫn, handshake và permission phụ thuộc OS/JDK. Không dựa vào tên socket như một security control độc lập.

Nếu một user có thể attach vào JVM của user khác, họ có thể có khả năng đọc trạng thái hoặc yêu cầu nạp code trong process đó. Cần chạy từng service bằng OS identity riêng và giới hạn quyền shell/exec vào host/container.

## 6. Attach trên Linux, Windows và container

### 6.1. Linux

Trên Linux, xác minh process owner và PID:

~~~bash
ps -o pid,ppid,user,group,args -p <pid>
ps -L -p <pid> -o pid,tid,user,stat,comm
~~~

Kiểm tra process namespace, temp directory và giới hạn quyền OS. Các chính sách ptrace, user namespace, mount namespace và container runtime có thể ảnh hưởng công cụ chẩn đoán.

Không giả định root hoặc cùng username luôn là đủ trong mọi container: PID namespace, UID mapping, filesystem và runtime security policy vẫn có thể ngăn attach.

### 6.2. Windows

Trên Windows, attach và process inspection chịu ảnh hưởng bởi user identity, process access rights, session, named pipe/IPC implementation và chính sách bảo mật endpoint. Dùng đúng JDK tools và quyền của service account; không cấp quyền administrator thường trực chỉ để dashboard lấy metrics.

### 6.3. Container và Kubernetes

Trong container, công cụ attach thường phải nhìn thấy target PID trong cùng PID namespace và có quyền truy cập IPC/process cần thiết. Một công cụ trên host có thể nhìn thấy host PID trong khi container nhìn PID khác.

Quyền kubectl exec, debug container hoặc chia sẻ process namespace có thể làm tăng quyền truy cập runtime. RBAC cho exec/ephemeral container, quyền vào node và secret volume đều thuộc cùng trust boundary.

Không bật privileged container hoặc chia sẻ host PID namespace rộng rãi chỉ để attach tiện hơn. Thiết kế đường chẩn đoán có kiểm soát và thử nghiệm trên đúng runtime deployment.

## 7. Java instrumentation agent

Java agent dùng API java.lang.instrument.Instrumentation để nhận thông tin class và, nếu được hỗ trợ/cấp capability, biến đổi bytecode.

Hai entry point chính:
- premain(String, Instrumentation): được gọi khi agent nạp lúc JVM startup.
- agentmain(String, Instrumentation): được gọi khi agent nạp động vào JVM đang chạy.

Manifest của agent có thể khai báo:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.TraceAgent
Agent-Class: com.example.TraceAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

Ví dụ entry point đơn giản:

~~~java
import java.lang.instrument.Instrumentation;

public final class TraceAgent {
    public static void premain(String args, Instrumentation inst) {
        System.out.println("Trace agent started at JVM startup");
    }

    public static void agentmain(String args, Instrumentation inst) {
        System.out.println("Trace agent attached dynamically");
    }
}
~~~

Đây chỉ là ví dụ minh họa lifecycle. Agent thực tế nên dùng logging an toàn, xử lý lỗi, giới hạn overhead và không ghi payload hoặc secret.

### 7.1. Redefine và retransform

Instrumentation có thể cung cấp khả năng:
- Đăng ký ClassFileTransformer.
- Retransform class đã load nếu JVM và agent hỗ trợ.
- Redefine class theo giới hạn của Instrumentation API.
- Truy vấn loaded classes và một số thông tin runtime.

Redefinition thông thường không cho phép tùy ý thay đổi schema class như thêm/xóa field hoặc method, đổi superclass/interface. Giới hạn cụ thể phải xem Instrumentation specification và JVM implementation.

Các capability như Can-Redefine-Classes và Can-Retransform-Classes phải được khai báo phù hợp trong manifest và được runtime hỗ trợ. Không giả định agent có mọi capability chỉ vì load thành công.

## 8. Native JVMTI agent

JVMTI là giao diện native dành cho tooling. Agent thường được nạp qua:
- -agentlib:<name>[=<options>]
- -agentpath:<absolute-path>[=<options>]

Ở startup, native agent có thể cung cấp Agent_OnLoad. Khi attach động, runtime/tool có thể gọi Agent_OnAttach nếu agent và VM hỗ trợ.

JVMTI có thể cung cấp event và chức năng về thread, class loading, method entry/exit, heap, monitor, breakpoint hoặc bytecode instrumentation tùy capability được cấp.

Native agent chạy trong process và có thể làm crash JVM nếu có memory corruption, ABI mismatch, race condition hoặc lỗi native. Kiểm tra:
- Architecture và ABI của thư viện.
- JDK/JVMTI compatibility.
- Native dependency và dynamic loader path.
- Symbol/build ID.
- Thread safety và lifetime của pointer.
- Overhead của event và callback.

Native agent có quyền tác động sâu vào process. Chỉ nạp binary đã được kiểm chứng nguồn gốc và tương thích.

## 9. Startup loading và dynamic loading

### 9.1. Startup Java agent

Nạp Java agent khi JVM khởi động:

~~~bash
java -javaagent:/opt/agents/trace-agent.jar=mode=observe -jar app.jar
~~~

JVM gọi premain trước khi gọi main của ứng dụng theo agent startup sequence. Đây thường là lựa chọn dễ kiểm soát hơn khi agent là thành phần bắt buộc của deployment.

Ưu điểm:
- Agent và version được khai báo rõ trong deployment manifest.
- Có thể kiểm tra checksum/signature trước khi process chạy.
- Không cần attach client có quyền vào JVM sau startup.
- Policy dynamic loading có thể được siết mà agent vẫn hoạt động.
- Dễ tái lập giữa staging và production.

Rủi ro vẫn tồn tại: agent startup có thể làm thay đổi bytecode, startup time, memory và performance. Phải kiểm thử agent cùng application build.

### 9.2. Startup native agent

Nạp native agent lúc startup:

~~~bash
java -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005 -jar app.jar
~~~

Hoặc:

~~~bash
java -agentpath:/opt/agents/libprofiler.so=mode=cpu -jar app.jar
~~~

Ví dụ JDWP là debugger interface và cần được bảo vệ nghiêm ngặt. Không bind debugger port ra mạng công cộng. Agent native phải khớp OS, architecture và ABI.

### 9.3. Dynamic Java agent

Attach API có thể yêu cầu nạp agent vào JVM đang chạy:

~~~java
vm.loadAgent("/opt/agents/trace-agent.jar", "mode=observe");
~~~

Dynamic loading hữu ích cho profiler hoặc điều tra tạm thời, nhưng agent được thêm sau khi ứng dụng đã chạy có thể thay đổi behavior bất ngờ. Cần ghi nhận ai yêu cầu, agent nào, checksum nào, thời điểm nào và options nào.

### 9.4. Dynamic native agent

Attach API có các phương thức như loadAgentLibrary hoặc loadAgentPath tùy JDK. Native agent được nạp động có thể có tác động sâu và rủi ro crash tương tự native agent startup.

Chỉ dùng khi thật sự cần và đã xác nhận runtime/agent support. Nếu có thể, chuyển instrumentation cần thiết sang startup configuration.

## 10. JDK 21 và thay đổi chính sách dynamic agent loading

JEP 451 được triển khai trong JDK 21 để chuẩn bị hạn chế việc nạp agent động. Khi agent được nạp động trên JDK 21, JVM phát cảnh báo về việc một Java agent đã được load dynamically. Mục tiêu là làm rõ rằng dynamic agent loading có thể thay đổi behavior của ứng dụng đang chạy và cần được quản trị.

Một số điểm quan trọng:
- JDK 21 vẫn cho phép dynamic agent loading theo mặc định, nhưng phát cảnh báo.
- Trên JDK 21, -XX:+EnableDynamicAgentLoading thể hiện rõ deployment chủ động chấp nhận dynamic loading và loại bỏ cảnh báo; nó không phải bước bật một tính năng đang bị tắt theo mặc định ở release này.
- Trong một JDK release sau đó, nếu dynamic loading bị tắt theo mặc định, flag này có thể là opt-in cần thiết để cho phép lại, tùy chính sách của runtime.
- -Djdk.instrument.traceUsage có thể giúp truy vết việc sử dụng Instrumentation API trong quá trình điều tra.
- JEP 451 chuẩn bị cho khả năng dynamic loading bị tắt theo mặc định trong một JDK release tương lai.
- Startup agent qua -javaagent hoặc native startup agent là một cơ chế riêng; cảnh báo dynamic loading không đồng nghĩa mọi startup agent bị cấm.

Chính sách thực tế phụ thuộc JDK major, vendor, update release và flags. Không suy ra trạng thái của JDK 22/23/24/25 chỉ từ hành vi JDK 21. Hãy kiểm tra release notes và thử trên đúng binary production dự kiến.

### 10.1. Khi nào dùng EnableDynamicAgentLoading?

Dùng opt-in rõ ràng khi:
- Một profiler/diagnostic workflow thực sự cần nạp agent sau startup.
- Công cụ đã được phê duyệt và pin version/checksum.
- Quyền attach bị giới hạn cho operator/service identity cụ thể.
- Có audit, change record và thời hạn cho phép.
- Đã đo overhead và có kế hoạch rollback.

Không thêm flag chỉ để xóa warning nếu chưa xác định agent nào tạo warning và vì sao nó cần dynamic loading.

### 10.2. Truy tìm agent gây warning

Kiểm tra:
- Startup command line có -javaagent, -agentlib hoặc -agentpath nào?
- Library nào gọi Attach API hoặc self-attach?
- Build/test tool có tự nạp agent không?
- Agent nào được nạp sau startup và bởi process/user nào?
- Có JFR/agent/monitoring product version mới cần thay đổi cấu hình không?

Dùng -Djdk.instrument.traceUsage trong môi trường phù hợp để tìm call site sử dụng Instrumentation API. Property này hỗ trợ điều tra; không phải cơ chế authorization hoặc audit đầy đủ.

## 11. DisableAttachMechanism khác với tắt dynamic agent

HotSpot có flag:

~~~bash
-XX:+DisableAttachMechanism
~~~

Flag này tắt attach mechanism của JVM. Hệ quả có thể gồm:
- jcmd và công cụ dựa trên attach không kết nối được.
- Attach API không thể attach vào process theo cơ chế đó.
- Dynamic Java/native agent qua attach không hoạt động.
- Một số workflow lấy thread dump/JFR hoặc diagnostic command qua attach bị ảnh hưởng.

Đây là biện pháp rộng hơn việc tắt dynamic agent loading. Nếu chỉ muốn kiểm soát việc thêm agent sau startup, hãy dùng chính sách dynamic loading mà JDK hỗ trợ và giữ diagnostic attach cần thiết nếu threat model cho phép.

Trước khi bật DisableAttachMechanism:
1. Liệt kê jcmd, profiler, APM, JFR automation và công cụ incident đang dùng.
2. Xác định đường thay thế như JFR startup/continuous recording hoặc metrics exporter.
3. Kiểm tra công cụ có dùng Attach API ngầm không.
4. Thử trên staging với cùng JDK và deployment image.
5. Ghi cách lấy thread dump, heap dump và diagnostics khi incident.
6. Chỉ rollout khi operator vẫn có quy trình hỗ trợ sự cố.

Không coi flag này là thay thế cho OS account separation, container RBAC hoặc bảo vệ file dump.

## 12. Self-attach và giới hạn của nó

Attach API thường ngăn một JVM tự attach vào chính mình theo mặc định. Trên HotSpot có thể cho phép bằng:

~~~bash
-Djdk.attach.allowAttachSelf=true
~~~

Một số công cụ profiler hoặc mocking framework dùng self-attach để nạp agent vào process hiện tại. Cách này có thể tạo warning dynamic loading và phụ thuộc JDK policy.

Self-attach:
- Không phải cơ chế bảo vệ chống attach từ user khác.
- Không thay thế authorization cho process.
- Có thể không hoạt động khi Attach mechanism bị disable.
- Có thể không tương thích với runtime image thiếu module jdk.attach.
- Cần được kiểm thử với JDK và version của tool.

Ưu tiên cấu hình agent qua -javaagent khi có thể. Nếu công cụ bắt buộc self-attach, ghi rõ lý do, version và flag cần thiết trong deployment/test configuration.

## 13. Module system và các thay đổi encapsulation

Từ JDK 9, Java Platform Module System (JPMS) chia runtime thành module. Attach API nằm trong jdk.attach; Instrumentation API nằm trong java.instrument. Một custom runtime image có thể loại bỏ module hoặc tool không cần thiết.

Các thư viện agent cũ có thể truy cập JDK internals bằng reflection hoặc instrumentation. Encapsulation được tăng cường qua các release; option --add-opens có thể được dùng như giải pháp tương thích có mục tiêu trong một số trường hợp.

Ví dụ:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

Chỉ mở package cụ thể cho module cần thiết. Tránh thêm hàng loạt --add-opens mà không biết thư viện nào cần và vì sao.

Từ JDK 17, option --illegal-access không còn là cách khôi phục hành vi truy cập rộng như các release chuyển tiếp trước đó. Kiểm tra warning và nâng cấp agent/library để dùng API được hỗ trợ. Mỗi lần nâng JDK nên test class transformation, reflection, module path và agent compatibility.

## 14. Security Manager và thay đổi chính sách bảo mật theo JDK

Security Manager là cơ chế sandbox cũ của Java. Chính sách này đã thay đổi qua các release:
- JDK 17 deprecated Security Manager for removal.
- JDK 18–23 tiếp tục giai đoạn chuyển tiếp; ứng dụng có thể còn warning hoặc policy hạn chế tùy release.
- JDK 24 thực hiện JEP 486, permanently disable Security Manager. Ứng dụng không thể dựa vào Security Manager để sandbox code trên release này.

Nếu ứng dụng hoặc agent dựa vào Policy, Permission hoặc System.setSecurityManager, phải kiểm kê và thiết kế lại trước khi nâng cấp. Không giả định policy file cũ tiếp tục bảo vệ code.

Các lớp kiểm soát thay thế thường nằm ở:
- OS user/group và filesystem permissions.
- Container/VM isolation và namespace.
- Network policy, firewall và service identity.
- Seccomp/AppArmor/SELinux hoặc control tương ứng của nền tảng.
- Secret manager, credential rotation và least privilege.
- Giới hạn CPU, memory, PID và file descriptor.

Đây là thay đổi khác với dynamic agent loading. Một JDK có thể thay đổi Security Manager policy và agent loading policy ở các mốc khác nhau; phải quản lý từng chính sách riêng.

## 15. Ma trận tương thích theo JDK

Bảng dưới đây là định hướng lịch sử/chính sách, không thay thế release notes của vendor:

| Mốc JDK | Điểm cần kiểm tra |
|---|---|
| JDK 8 | Attach API/agent có trước module system; kiểm tra tools và legacy security behavior |
| JDK 9 | JPMS xuất hiện; xác minh module jdk.attach/java.instrument và module path |
| JDK 16–17 | Encapsulation JDK internals mạnh hơn; JDK 17 deprecates Security Manager for removal |
| JDK 21 | JEP 451 cảnh báo dynamic agent loading; kiểm tra opt-in và self-attach |
| JDK 24 | Security Manager bị vô hiệu hóa vĩnh viễn theo JEP 486 |
| JDK release khác/vendor build | Xác minh chính sách dynamic agent, flags, attach implementation và tooling theo đúng release |

Với mỗi JDK trong support matrix, ghi:
- Attach API có sẵn không?
- jcmd và các diagnostic command nào được hỗ trợ?
- Startup Java/native agent có hoạt động không?
- Dynamic Java/native agent có được cho phép mặc định không?
- Có warning hoặc opt-in flag nào?
- Self-attach có được hỗ trợ không?
- DisableAttachMechanism ảnh hưởng công cụ nào?
- Agent có dùng internal API hoặc Security Manager không?
- JFR/Instrumentation/JVMTI capabilities có thay đổi không?

## 16. Kiểm thử agent và attach trước khi nâng cấp

### 16.1. Inventory agent

Lập danh sách:
- Tên, vendor, version và checksum.
- Java agent hay native JVMTI agent.
- Startup hay dynamic loading.
- Premain-Class/Agent-Class hoặc native library path.
- Capability redefine/retransform.
- JDK/OS/architecture được hỗ trợ.
- Mục đích, owner và thời hạn sử dụng.
- Secret/configuration mà agent đọc.
- Overhead CPU, memory và startup.

Tìm agent được thêm gián tiếp bởi APM, profiler, test framework, application server hoặc observability sidecar.

### 16.2. Test startup path

Chạy candidate bằng cùng -javaagent/-agentlib/-agentpath như production. Xác minh:
- Agent được load đúng một lần.
- Startup không fail do manifest hoặc native library.
- Bytecode transformer tương thích với JDK/framework mới.
- Application class loading và main startup thành công.
- Không có warning/error ngoài dự kiến.
- CPU, heap và startup time nằm trong ngân sách.

### 16.3. Test dynamic path

Nếu dynamic loading là yêu cầu:
1. Chạy JVM candidate với policy được xác định.
2. Xác minh attach client có quyền phù hợp.
3. Nạp đúng agent version và checksum.
4. Kiểm tra warning/flag behavior của release.
5. Xác nhận agentmain hoặc Agent_OnAttach chạy.
6. Đo overhead và tác động tới request đang xử lý.
7. Xác minh detach/cleanup và hành vi sau khi agent lỗi.
8. Thử trường hợp dynamic loading bị từ chối.

Nếu dynamic loading không phải yêu cầu, test rằng deployment không phụ thuộc nó. Đừng chỉ tắt flag rồi chờ production mới phát hiện profiler hoặc test harness tự attach.

### 16.4. Kiểm thử công cụ chẩn đoán khi siết attach

Nếu bật DisableAttachMechanism hoặc hạn chế attach:
- Kiểm tra jcmd/jstack/jmap/JFR workflow bị ảnh hưởng thế nào.
- Kiểm tra agent monitoring vẫn hoạt động nếu đã chuyển sang startup.
- Xác minh có thể lấy evidence bằng đường khác.
- Kiểm tra runbook và operator permissions.
- Ghi rõ công cụ nào không còn dùng được.

## 17. Chuyển dynamic agent sang startup loading

Một kế hoạch migration có thể gồm:

1. Xác định library/framework đang self-attach hoặc gọi Attach API.
2. Tìm bản phát hành hỗ trợ startup agent.
3. Đưa agent vào dependency/artifact manifest và pin checksum.
4. Thêm -javaagent hoặc native startup flag vào deployment config.
5. Chạy integration/load test với cùng agent.
6. Xác minh không còn dynamic load warning ngoài dự kiến.
7. Gỡ self-attach workaround hoặc flag chỉ dùng tạm.
8. Siết dynamic loading nếu policy và JDK hỗ trợ.
9. Chỉ bật DisableAttachMechanism nếu không còn diagnostic attach cần thiết.
10. Cập nhật runbook, rollback và support matrix.

Không phải agent nào cũng hỗ trợ startup loading hoặc có cùng semantics khi chạy từ premain thay vì agentmain. Kiểm tra tài liệu của vendor và thử chức năng thực tế trước khi chuyển.

## 18. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| jcmd không thấy PID | Khác user/namespace, JVM không attach được, PID sai | Kiểm tra process owner, namespace và JDK tools |
| Attach API báo không thể attach | Attach mechanism bị disable hoặc IPC/permission lỗi | Kiểm tra DisableAttachMechanism, temp dir và OS policy |
| Self-attach bị từ chối | Chưa bật allowAttachSelf hoặc JDK/tool policy | Xác minh nhu cầu và cấu hình test riêng |
| Dynamic agent warning | Agent được load sau startup trên JDK có cảnh báo | Xác định caller và chuyển sang startup nếu phù hợp |
| Dynamic agent bị từ chối | Policy/release không cho phép hoặc chưa opt-in | Kiểm tra JDK release, EnableDynamicAgentLoading và agent docs |
| Agent load nhưng không instrument class | Transformer registration/capability/class đã load | Kiểm tra manifest, retransformation và class loader |
| NoClassDefFoundError với Attach API | Runtime image thiếu jdk.attach hoặc module không resolve | Kiểm tra jlink modules và toolchain |
| Native agent crash | ABI, symbol, pointer lifetime hoặc race | Dùng core, exact symbols và sanitizer |
| Agent lỗi sau nâng JDK | Internal API/JPMS/bytecode behavior đổi | Nâng agent, kiểm tra --add-opens có mục tiêu |
| SecurityManager dependency không còn chạy | JDK mới vô hiệu hóa Security Manager | Thiết kế lại isolation ở OS/container |

Không dùng -XX:+DisableAttachMechanism như cách sửa lỗi jcmd nếu công cụ cần attach. Đó là flag tắt chính cơ chế mà công cụ đang cần.

## 19. Mô hình quyền và quy trình vận hành an toàn

Thiết kế access theo mức rủi ro:
- Build/release pipeline được phép đưa agent đã kiểm chứng vào startup config.
- Runtime service account chỉ đọc agent/config cần thiết.
- Monitoring account chỉ có quyền metrics cần thiết.
- Operator có quyền diagnostic theo incident và thời hạn.
- Security/platform team quản lý policy, image, network và audit.
- Không cho user không tin cậy upload agent path hoặc options để chạy trong JVM.

Agent được thực thi với quyền của process. Nếu process có quyền đọc secret, database credential hoặc dữ liệu khách hàng, agent có thể tiếp cận dữ liệu đó trong giới hạn runtime/OS. Không coi Java agent là plugin vô hại.

Ghi lại agent identity, version, hash, source, loading time, initiator, options và approval. Không log secret trong agent options hoặc command line. Gỡ bỏ agent hoặc restart theo quy trình nếu agent có behavior ngoài dự kiến.

## 20. Checklist trước khi đổi JDK hoặc attach policy

- [ ] Liệt kê mọi Java agent và native JVMTI agent.
- [ ] Xác định startup loading hay dynamic loading.
- [ ] Ghi version, checksum, vendor, owner và mục đích.
- [ ] Xác minh module jdk.attach/java.instrument có trong runtime image.
- [ ] Kiểm tra Attach API, jcmd và diagnostic commands trên từng JDK.
- [ ] Kiểm tra JEP 451 behavior và dynamic agent policy của JDK mục tiêu.
- [ ] Xác minh có cần EnableDynamicAgentLoading hay không.
- [ ] Tìm self-attach và kiểm tra jdk.attach.allowAttachSelf.
- [ ] Đánh giá DisableAttachMechanism có phá runbook hay không.
- [ ] Kiểm tra JPMS, internal API và --add-opens có mục tiêu.
- [ ] Kiểm tra Security Manager dependency khi nâng qua JDK 17/24.
- [ ] Kiểm tra native agent ABI, architecture và symbol.
- [ ] Đo startup, CPU, memory, latency và agent overhead.
- [ ] Test dynamic loading bị từ chối nếu policy yêu cầu.
- [ ] Giới hạn OS/container/RBAC và audit attach access.
- [ ] Chuẩn bị rollback và đường chẩn đoán thay thế.

## 21. Ghi nhớ

Attach cho phép công cụ kết nối tới JVM đang chạy; Java instrumentation agent và native JVMTI agent là code được nạp vào process. Attach có thể phục vụ jcmd/JFR/thread diagnostics mà không nhất thiết nạp agent. Agent có thể được nạp lúc startup hoặc dynamic qua Attach API, nhưng cả hai con đường đều cần kiểm soát nguồn gốc và quyền.

Từ JDK 21, JEP 451 cảnh báo dynamic agent loading và chuẩn bị thay đổi mặc định trong release tương lai. Trên JDK 21, EnableDynamicAgentLoading thể hiện deployment chấp nhận dynamic loading và loại bỏ cảnh báo; ở release sau, flag này có thể là opt-in để bật lại nếu mặc định đã chuyển sang tắt. Hãy kiểm tra chính xác JDK/vendor thay vì suy ra từ một major version. DisableAttachMechanism tắt attach rộng hơn và có thể làm hỏng workflow chẩn đoán. Self-attach là trường hợp riêng, không phải security boundary.

JPMS từ JDK 9 ảnh hưởng module jdk.attach/java.instrument; JDK 17 deprecated Security Manager for removal và JDK 24 permanently disables it theo JEP 486. Đây là các thay đổi policy riêng cần được đưa vào compatibility matrix.

Ưu tiên startup agent có version/checksum được pin khi instrumentation là yêu cầu cố định. Chỉ cho phép dynamic loading khi có nhu cầu, approval, audit và quyền tối thiểu. Chạy test trên đúng JDK, OS, container image và agent version; xác minh cả trường hợp được phép lẫn bị từ chối trước khi rollout.
