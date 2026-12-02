# Kiểm chứng tiến trình, cổng và tài nguyên sau khi dừng

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Phân biệt dừng một web application, dừng nhận request và dừng toàn bộ tiến trình Tomcat.
- Thực hiện shutdown theo đúng cơ chế quản lý trên Linux và Windows.
- Xác định đúng PID và đúng instance Tomcat khi máy chủ chạy nhiều instance hoặc nhiều tiến trình Java.
- Kiểm tra listener, kết nối TCP và trạng thái cổng sau khi dừng.
- Phân biệt socket còn ở TIME_WAIT với một tiến trình vẫn đang lắng nghe.
- Xác minh việc giải phóng file descriptor, handle, thread, connection pool và tài nguyên bên ngoài.
- Điều tra trường hợp service báo đã dừng nhưng tiến trình hoặc cổng vẫn tồn tại.

## 2. “Tomcat đã dừng” có nghĩa là gì?

Khi kiểm tra kết quả shutdown, cần xác định chính xác đối tượng vừa được yêu cầu dừng. Tomcat có nhiều cấp vòng đời:

| Trạng thái | Điều đã xảy ra | Điều vẫn có thể còn chạy |
|---|---|---|
| Một Servlet hoặc component đã bị hủy | Component không còn phục vụ request theo mapping tương ứng | Web application, Context, Connector và JVM |
| Một Context đã stop/reload | Một web application đã dừng hoặc được nạp lại | Các Context khác, Host, Engine, Connector và JVM |
| Connector đã pause | Connector tạm ngừng nhận request mới theo cơ chế của nó | JVM, Container, session và các kết nối đang được xử lý |
| Tomcat Server đã stop | Catalina đã thực hiện lifecycle stop cho server và các thành phần thuộc nó | Tiến trình JVM có thể còn ở giai đoạn cleanup hoặc bị giữ bởi thread/hook |
| Tiến trình JVM đã exit | Hệ điều hành đã kết thúc tiến trình Java | Dữ liệu ngoài tiến trình như log, file đã ghi, session được lưu bền vững hoặc tài nguyên ở hệ thống khác |

Trong vận hành production, yêu cầu thường là dừng toàn bộ instance Tomcat. Khi đó cần xác minh đồng thời ba điều: đúng tiến trình đã kết thúc, các cổng do instance sở hữu đã không còn listener của tiến trình đó, và các tài nguyên do tiến trình giữ đã được giải phóng.

Một ứng dụng Spring Boot nhúng Tomcat là trường hợp khác: dừng embedded Tomcat có thể chỉ dừng web server bên trong ứng dụng, còn JVM vẫn chạy các thành phần khác. Vì vậy, phải xác định đang vận hành Tomcat standalone hay embedded trước khi kết luận dựa trên PID.

## 3. Shutdown diễn ra như thế nào?

Với Tomcat standalone, yêu cầu shutdown thường đi qua một trong hai cơ chế:

- Gửi lệnh shutdown đến cổng điều khiển của phần tử Server trong server.xml, thông qua script Catalina hoặc công cụ quản trị tương ứng.
- Dừng tiến trình bằng service manager hoặc cơ chế quản lý tiến trình của hệ điều hành. Service wrapper có thể gửi tín hiệu dừng và chờ Tomcat kết thúc theo cấu hình.

Trong lúc dừng, Catalina thực hiện lifecycle stop cho các thành phần. Connector ngừng tiếp nhận kết nối mới; Container và web application dừng theo thứ tự lifecycle; Servlet, Filter và Listener nhận callback kết thúc tương ứng; các tài nguyên do ứng dụng quản lý cần được đóng. Sau đó các shutdown hook và thành phần còn lại của JVM hoàn tất công việc trước khi tiến trình exit.

~~~mermaid
flowchart TD
    A[Đưa node ra khỏi load balancer] --> B[Chờ request đang chạy hoàn tất]
    B --> C[Gửi lệnh stop qua service hoặc Catalina]
    C --> D[Connector ngừng nhận kết nối mới]
    D --> E[Container và Context thực hiện lifecycle stop]
    E --> F[Servlet / Filter / Listener giải phóng tài nguyên]
    F --> G[JVM hoàn tất shutdown hooks]
    G --> H[Tiến trình Java exit]
    H --> I[Kiểm tra PID, listener, socket và tài nguyên]
~~~

Đây là luồng khái quát. Thứ tự chi tiết phụ thuộc phiên bản, cấu hình và service wrapper. Một lệnh stop thành công chỉ cho biết yêu cầu đã được chấp nhận hoặc service manager đã hoàn tất bước của nó; vẫn cần kiểm tra trạng thái tiến trình thực tế.

### 3.1. Rút node khỏi lưu lượng trước khi stop

Với hệ thống có reverse proxy hoặc load balancer, nên đánh dấu node là draining hoặc loại node khỏi pool trước khi dừng. Sau đó chờ các request đang chạy, tác vụ async và kết nối cần duy trì hoàn tất theo chính sách của hệ thống.

Không nên giả định một lệnh shutdown của Tomcat tự động bảo đảm mọi request đang xử lý đều được drain theo SLA của ứng dụng. WebSocket, async request, upload/download dài hoặc tác vụ nền có thể có vòng đời riêng. Thời gian chờ cần phù hợp với timeout ở load balancer, proxy và ứng dụng.

### 3.2. Cổng shutdown

Trong cấu hình mẫu, phần tử Server có thể khai báo cổng shutdown:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service và các thành phần Tomcat -->
</Server>
~~~

Cổng 8005 là giá trị thường thấy trong cấu hình mẫu, không phải giá trị bắt buộc của mọi instance. Hãy đọc cấu hình thực tế, kể cả khi giá trị được thay bằng placeholder. Nếu port được đặt thành -1, cổng shutdown bị vô hiệu hóa và không thể dùng kênh này để yêu cầu dừng.

Cổng shutdown là kênh điều khiển của server, không phải HTTP Connector. Không công khai cổng này ra mạng người dùng. Giới hạn địa chỉ bind, firewall và quyền truy cập theo yêu cầu của phiên bản Tomcat. Chuỗi shutdown trong cấu hình không nên được xem là biện pháp bảo mật duy nhất.

## 4. Dừng đúng instance Tomcat

Một máy chủ có thể chạy nhiều Tomcat instance, hoặc nhiều ứng dụng Java dùng chung máy. Trước khi dừng, cần xác định:

- Tên service hoặc systemd unit đang quản lý instance.
- CATALINA_BASE của instance.
- PID và command line của tiến trình Java.
- Cổng HTTP, HTTPS, AJP, shutdown và JMX thực tế.
- Tiến trình đó là Tomcat standalone hay JVM chứa embedded Tomcat.

CATALINA_HOME chỉ ra bộ cài Tomcat; CATALINA_BASE chỉ ra cấu hình và dữ liệu của instance. Hai instance có thể dùng chung CATALINA_HOME nhưng có CATALINA_BASE, PID, log và cổng khác nhau. Dừng một instance không có nghĩa là dừng các instance còn lại.

### 4.1. Dừng bằng systemd trên Linux

Nếu Tomcat được quản lý bởi systemd, dùng đúng tên unit:

~~~sh
sudo systemctl stop tomcat
sudo systemctl status tomcat --no-pager
sudo systemctl show tomcat -p ActiveState -p SubState -p MainPID
sudo journalctl -u tomcat -n 100 --no-pager
~~~

Thay tomcat bằng tên unit thực tế. Trạng thái mong đợi thường là inactive/stopped và MainPID bằng 0. Đọc log cùng thời điểm để biết service dừng bình thường, bị timeout hay bị service manager buộc kết thúc.

Nếu chạy standalone bằng script Catalina, phải dùng đúng CATALINA_HOME và CATALINA_BASE:

~~~sh
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat-shop
"$CATALINA_HOME/bin/catalina.sh" stop -wait 30
~~~

Tham số thời gian chờ và tùy chọn force có thể khác theo phiên bản script. Chỉ dùng tùy chọn force sau khi đã xác định đúng PID và đã kiểm tra vì sao shutdown bình thường không hoàn tất. Với instance do systemd quản lý, ưu tiên systemctl stop để service manager theo dõi lifecycle và giới hạn thời gian.

### 4.2. Dừng bằng Windows Service

Tên service phụ thuộc cách cài đặt và tên instance. Trước tiên tìm đúng service:

~~~powershell
Get-Service -Name '*Tomcat*'
~~~

Sau khi xác nhận đúng service, yêu cầu dừng và kiểm tra:

~~~powershell
Stop-Service -Name 'Tomcat10'
Get-Service -Name 'Tomcat10'
sc.exe queryex Tomcat10
~~~

Tomcat cài bằng Windows Service thường dùng Apache Commons Daemon/Procrun hoặc service wrapper tương ứng. Tên ví dụ Tomcat10 không nhất thiết trùng với tên trên máy. Nếu service chạy nhiều instance, phải đối chiếu tên, executable path và PID trước khi thao tác.

Không dùng Stop-Process với mọi tiến trình java.exe trên máy. Máy có thể chạy nhiều dịch vụ Java độc lập. Nếu service không dừng, điều tra service log, PID, command line và stop timeout trước khi cân nhắc kết thúc tiến trình.

## 5. Xác minh tiến trình đã exit

Thông báo “stop command succeeded” chưa đủ để chứng minh tiến trình Java đã kết thúc. Hãy kiểm tra PID, command line và trạng thái service.

### 5.1. Linux

Lấy PID do systemd quản lý:

~~~sh
systemctl show tomcat -p MainPID -p ActiveState -p SubState
~~~

Tìm các tiến trình Tomcat:

~~~sh
pgrep -af 'org.apache.catalina.startup.Bootstrap'
~~~

Nếu đã ghi nhận PID trước khi stop, kiểm tra riêng PID đó:

~~~sh
ps -o pid,ppid,user,stat,etime,args -p 24680
~~~

Thay 24680 bằng PID thực tế. Nếu không còn dòng tiến trình tương ứng và MainPID của unit là 0, đây là bằng chứng tốt cho thấy instance đã exit. Nếu PID vẫn tồn tại, kiểm tra command line và thời điểm tạo tiến trình để chắc chắn đó vẫn là cùng tiến trình, vì hệ điều hành có thể tái sử dụng PID sau khi một tiến trình kết thúc.

CATALINA_PID có thể được cấu hình để script lưu PID của instance. File PID còn tồn tại sau shutdown không tự chứng minh tiến trình còn chạy; đó có thể là file cũ. Đối chiếu PID trong file với process table, command line, CATALINA_BASE và service manager trước khi kết luận hoặc dọn file.

### 5.2. Windows

Lấy PID của Windows service:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
    Select-Object Name, State, ProcessId, PathName
~~~

Nếu đã ghi nhận PID, kiểm tra process và command line:

~~~powershell
$tomcatPid = 24680
Get-Process -Id $tomcatPid -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "ProcessId=$tomcatPid" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine
~~~

Nếu Get-Process không trả về đối tượng và service ở trạng thái Stopped với ProcessId bằng 0, tiến trình service đã kết thúc. Nếu service đã Stopped nhưng PID cũ vẫn tồn tại, kiểm tra xem PID có bị tái sử dụng hay đó là tiến trình con/tiến trình Java độc lập.

### 5.3. Xác định đúng tiến trình khi có nhiều Java process

Không dùng tên java.exe hoặc java chung để kết luận. Hãy đối chiếu command line, đường dẫn Java, tham số catalina.base/catalina.home, user chạy tiến trình, parent process và service unit. Một tiến trình Java có thể không dùng Bootstrap nếu Tomcat được nhúng trong ứng dụng.

## 6. Xác minh cổng và socket sau khi dừng

Tomcat thường có nhiều cổng. Cần kiểm tra danh sách cổng hiệu lực của đúng instance, không chỉ kiểm tra cổng HTTP mặc định.

| Loại cổng | Ví dụ thường gặp | Vai trò |
|---|---:|---|
| HTTP Connector | 8080 | Nhận HTTP request |
| HTTPS Connector | 8443 | Nhận HTTPS request |
| AJP Connector | 8009 | Kết nối AJP nếu được bật |
| Shutdown | 8005 | Kênh điều khiển Server nếu được bật |
| JMX remote | Do vận hành cấu hình | Quản trị/giám sát JVM từ xa nếu bật |

Các con số trên chỉ là ví dụ. Connector có thể dùng port placeholder, port khác, bind vào địa chỉ cụ thể hoặc bị vô hiệu hóa. Đọc server.xml và cấu hình JVM thực tế trước khi kiểm tra.

### 6.1. Linux: kiểm tra listener

Liệt kê các TCP listener và tiến trình sở hữu:

~~~sh
sudo ss -ltnp
sudo lsof -nP -iTCP -sTCP:LISTEN
~~~

Có thể lọc theo một cổng cụ thể:

~~~sh
sudo ss -ltnp '( sport = :8080 or sport = :8443 or sport = :8009 )'
sudo fuser -v 8080/tcp
~~~

Sau khi Tomcat đã exit, các cổng do tiến trình đó sở hữu không còn trạng thái LISTEN. Nếu vẫn có listener trên cổng dự kiến, hãy xác định PID sở hữu. Có thể đó là instance Tomcat khác, reverse proxy, service khác hoặc một tiến trình còn sót.

### 6.2. Windows: kiểm tra listener

Dùng Get-NetTCPConnection:

~~~powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8443, 8009, 8005 } |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

Nếu biết PID của instance trước khi stop, có thể lọc theo tiến trình:

~~~powershell
$tomcatPid = 24680
Get-NetTCPConnection -State Listen |
    Where-Object { $_.OwningProcess -eq $tomcatPid } |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

Lệnh netstat là phương án thay thế:

~~~powershell
netstat -ano -p tcp
~~~

Đối chiếu cột PID với Get-Process hoặc Win32_Process. Không kết luận chỉ dựa trên việc một cổng vẫn xuất hiện trong output; cần đọc trạng thái TCP và tiến trình sở hữu.

## 7. Phân biệt LISTEN, ESTABLISHED và TIME_WAIT

Một lỗi chẩn đoán thường gặp là thấy cổng hoặc kết nối vẫn xuất hiện sau shutdown rồi kết luận Tomcat chưa dừng.

| TCP state | Ý nghĩa | Có chứng minh Tomcat còn chạy không? |
|---|---|---|
| LISTEN | Một socket đang chờ kết nối mới trên địa chỉ/cổng | Cần tìm PID sở hữu; nếu PID là tiến trình Tomcat thì instance chưa đóng listener |
| ESTABLISHED | Kết nối TCP đang hoạt động giữa hai đầu | Cần xác định endpoint và PID; có thể thuộc proxy hoặc ứng dụng khác |
| CLOSE_WAIT | Đầu bên kia đã đóng, local endpoint còn phải đóng socket | Có thể cho thấy ứng dụng local chưa đóng kết nối, nhưng phải xác định PID |
| FIN_WAIT hoặc LAST_ACK | Kết nối đang trong quá trình đóng | Không đủ để kết luận một server còn LISTEN |
| TIME_WAIT | Kernel giữ trạng thái một thời gian sau khi kết nối đóng để xử lý gói tin trễ và tránh nhầm lẫn kết nối | Không chứng minh tiến trình Tomcat còn chạy và không phải listener |

TIME_WAIT thường tồn tại sau khi tiến trình đã đóng socket. Trạng thái này do TCP stack của hệ điều hành quản lý và có thể còn hiển thị một thời gian. Không cần tìm một PID Tomcat đang chạy chỉ vì thấy TIME_WAIT.

Ngược lại, nếu cổng vẫn ở LISTEN, cần tìm process owner. Nếu PID sở hữu khác PID Tomcat đã dừng, một tiến trình khác đang dùng cổng. Nếu listener vẫn thuộc đúng PID Tomcat, tiến trình chưa hoàn tất shutdown hoặc lệnh stop nhắm nhầm instance.

~~~mermaid
flowchart TD
    A[Kiểm tra cổng sau stop] --> B{Có LISTEN?}
    B -->|Không| C{Còn PID Tomcat?}
    B -->|Có| D[Xác định PID sở hữu listener]
    D --> E{PID thuộc Tomcat mục tiêu?}
    E -->|Có| F[Shutdown chưa hoàn tất hoặc nhầm instance]
    E -->|Không| G[Điều tra tiến trình khác đang giữ cổng]
    C -->|Không| H[Kiểm tra TIME_WAIT và tài nguyên ngoài tiến trình]
    C -->|Có| I[Kiểm tra log, thread và giai đoạn cleanup]
~~~

## 8. Kiểm tra file descriptor, handle và thread

Khi tiến trình còn chạy hoặc shutdown bị treo, cần xem tài nguyên mà tiến trình đang giữ. Sau khi tiến trình exit hoàn toàn, hệ điều hành tự thu hồi địa chỉ không gian bộ nhớ, file descriptor, handle và socket thuộc tiến trình. Vì vậy, việc kiểm tra chi tiết thường phải thực hiện trước khi tiến trình biến mất hoặc khi nó đang mắc kẹt trong shutdown.

### 8.1. Linux

Xem file và socket đang mở của một PID:

~~~sh
sudo lsof -p 24680
ls -l /proc/24680/fd
~~~

Đếm số file descriptor:

~~~sh
find /proc/24680/fd -maxdepth 1 -type l | wc -l
~~~

Khi tiến trình vẫn còn tồn tại, lấy thread dump để tìm thread giữ JVM không thoát:

~~~sh
jcmd 24680 Thread.print
~~~

jcmd phải tương thích với JVM mục tiêu và thường cần cùng user hoặc quyền phù hợp. Nếu không có JDK tools, có thể dùng jstack phù hợp với phiên bản Java. Không chạy lệnh dump lặp lại liên tục; lấy một snapshot tại thời điểm shutdown bị treo và phân tích các thread đang chờ, bị block hoặc chạy tác vụ nền.

### 8.2. Windows

Khi tiến trình còn chạy, kiểm tra handle count và working set:

~~~powershell
$tomcatPid = 24680
Get-Process -Id $tomcatPid |
    Select-Object Id, ProcessName, HandleCount, WorkingSet64, StartTime
~~~

Có thể dùng Resource Monitor hoặc Process Explorer để xem handle, file, thread và socket của PID. Sau khi tiến trình exit, các handle thuộc tiến trình được Windows thu hồi; nếu cần biết handle nào gây chậm shutdown, phải quan sát trước khi tiến trình kết thúc.

## 9. Tài nguyên ứng dụng và hệ thống bên ngoài

Một tiến trình exit không đồng nghĩa mọi tác động của ứng dụng đã biến mất. Cần phân biệt tài nguyên do hệ điều hành gắn với process và tài nguyên nằm ngoài process.

| Tài nguyên | Khi JVM exit | Cách xác minh bổ sung |
|---|---|---|
| Heap và thread của JVM | Không gian bộ nhớ và thread thuộc process được hệ điều hành thu hồi | Xác nhận PID đã biến mất |
| TCP listener và socket local | Socket của process được đóng khi process kết thúc | Kiểm tra LISTEN, PID owner và TCP state |
| File descriptor/handle | Được hệ điều hành thu hồi | Kiểm tra khi process còn sống nếu shutdown bị treo |
| JDBC connection | Socket local đóng; database sẽ nhận biết kết nối mất theo cơ chế TCP/database | Kiểm tra connection/session phía database và log pool |
| Transaction database | Có thể rollback khi connection mất, tùy database và trạng thái transaction | Kiểm tra transaction còn mở, lock và log database |
| File log | File handle đóng khi process kết thúc; dữ liệu đã ghi vẫn còn trên đĩa | Kiểm tra log cuối cùng và quyền ghi |
| File tạm/cache trên đĩa | Không tự động biến mất chỉ vì JVM exit | Kiểm tra thư mục temp/work theo chính sách dọn dẹp |
| Session được lưu bền vững | Có thể còn tồn tại theo cấu hình Manager/Store | Kiểm tra chính sách persistence và thời hạn session |
| Tác vụ ở hệ thống khác | Không tự động dừng nếu đã được gửi sang queue hoặc service bên ngoài | Kiểm tra queue, scheduler và trạng thái job ở hệ thống sở hữu |

### 9.1. Connection pool và database

Ứng dụng nên đóng DataSource pool trong lifecycle shutdown. Nếu pool không được đóng, thread housekeeping hoặc connection có thể giữ JVM tiếp tục chạy. Nếu process đã bị kill, TCP connection local bị đóng khi hệ điều hành thu hồi socket; database sẽ phát hiện mất kết nối theo timeout hoặc cơ chế riêng.

Khi cần xác minh, kiểm tra số connection đang hoạt động theo user/schema của ứng dụng ở database, các transaction còn mở và lock. Không kết luận database đã sạch chỉ từ việc Tomcat PID biến mất; database là tiến trình độc lập và có thể cần thời gian phát hiện connection bị mất.

### 9.2. File tạm, work và log

Tomcat sử dụng các thư mục temp và work cho dữ liệu runtime, biên dịch JSP và tác vụ tạm. Một số file có thể được giữ lại sau khi shutdown để phục vụ lần khởi động sau hoặc để chẩn đoán. Không xóa toàn bộ thư mục work/temp khi còn instance khác dùng chung hoặc khi chưa xác định đúng CATALINA_BASE.

Log phải được flush/close theo lifecycle. Nếu log không có dòng kết thúc shutdown, kiểm tra log systemd/service wrapper và log JVM. Dòng log cuối cùng là một dấu mốc chẩn đoán, không phải bằng chứng duy nhất rằng tiến trình đã exit.

## 10. Khi service đã stopped nhưng PID hoặc cổng còn tồn tại

Điều tra theo thứ tự sau:

1. Xác nhận service name, unit file và PID mà service manager quản lý.
2. Đối chiếu PID với command line, user, CATALINA_BASE và thời điểm khởi chạy.
3. Kiểm tra listener còn tồn tại và PID sở hữu từng listener.
4. Nếu đúng PID Tomcat vẫn còn, xem log shutdown và thread dump để xác định component đang chờ.
5. Kiểm tra request dài, async task, WebSocket, executor do ứng dụng tạo, JDBC pool, thread-local, shutdown hook và listener không giải phóng tài nguyên.
6. Kiểm tra timeout của service manager. systemd có thể áp dụng giới hạn stop timeout và hành động kết thúc tiến trình khi quá hạn; Windows service wrapper cũng có timeout và cơ chế dừng riêng.
7. Chỉ cân nhắc kết thúc cưỡng bức sau khi đã xác định đúng PID, lưu log/dump cần thiết và đánh giá tác động của việc ngắt request hoặc transaction.

Một tiến trình Java có thể vẫn sống nhưng không còn listener vì nó đang chạy shutdown hook hoặc chờ thread không phải daemon kết thúc. Trong trường hợp đó, cổng đã đóng không có nghĩa JVM đã exit.

Nếu PID cũ không còn nhưng cổng vẫn LISTEN, tìm process owner mới. Có thể một instance khác tự khởi động lại, một service khác chiếm cổng hoặc PID đã được tái sử dụng. Không giết process chỉ vì nó đang giữ cổng từng thuộc Tomcat.

## 11. Bảng chẩn đoán nhanh

| Quan sát | Diễn giải có khả năng | Bước tiếp theo |
|---|---|---|
| Service inactive, MainPID=0, không còn PID Tomcat, không còn listener của instance | Shutdown thành công ở cấp process | Kiểm tra log cuối, database connection và tác vụ bên ngoài nếu cần |
| Service inactive nhưng PID Java còn tồn tại | Service wrapper có thể đã kết thúc nhưng JVM/child process vẫn chạy, hoặc PID đã được tái sử dụng | Kiểm tra command line, parent PID và service configuration |
| PID Tomcat còn, không có listener | JVM có thể đang ở giai đoạn cleanup hoặc bị giữ bởi thread/hook | Đọc log shutdown và lấy thread dump |
| PID không còn, cổng vẫn LISTEN | Một tiến trình khác đang giữ cổng hoặc instance tự khởi động lại | Xác định PID sở hữu listener |
| Chỉ còn TIME_WAIT | TCP stack đang giữ trạng thái kết nối đã đóng | Không xem đó là bằng chứng Tomcat còn chạy |
| Database vẫn thấy connection trong thời gian ngắn | Database chưa phát hiện peer đóng hoặc connection thuộc tiến trình khác | Đối chiếu client address, database user, session age và timeout |
| File PID còn nhưng process không tồn tại | PID file có thể đã stale | Xác minh service và PID reuse rồi mới dọn file |
| Process biến mất nhưng temp/work còn file | File runtime được giữ lại theo thiết kế hoặc do cleanup không xóa | Kiểm tra CATALINA_BASE và chính sách dọn dẹp, không xóa tùy tiện |

## 12. Ví dụ thực tế: dừng một node Tomcat trên Linux

Giả sử instance có systemd unit tomcat-shop, CATALINA_BASE là /srv/tomcat-shop và Connector dùng cổng 8080 cùng 8443.

Trước khi dừng, xác định PID và cổng:

~~~sh
sudo systemctl show tomcat-shop -p MainPID -p ActiveState
pgrep -af 'org.apache.catalina.startup.Bootstrap'
sudo ss -ltnp
~~~

Đưa node ra khỏi load balancer, chờ request đang chạy theo chính sách drain rồi dừng:

~~~sh
sudo systemctl stop tomcat-shop
sudo systemctl status tomcat-shop --no-pager
sudo systemctl show tomcat-shop -p MainPID -p ActiveState -p SubState
~~~

Kiểm tra listener:

~~~sh
sudo ss -ltnp '( sport = :8080 or sport = :8443 )'
~~~

Nếu unit inactive, MainPID bằng 0, PID Tomcat đã biến mất và không còn listener của instance trên hai cổng đó, có thể xác nhận process shutdown đã hoàn tất. Nếu vẫn thấy TIME_WAIT, đó là trạng thái TCP sau khi kết nối đóng; tiếp tục đối chiếu PID owner thay vì kết luận Tomcat còn chạy.

Nếu PID vẫn còn, thu thập log:

~~~sh
sudo journalctl -u tomcat-shop -n 200 --no-pager
~~~

Nếu tiến trình vẫn sống và có JDK tools, lấy thread dump:

~~~sh
sudo -u tomcat jcmd 24680 Thread.print
~~~

Thay user và PID theo máy thật. Từ thread dump, tìm các thread đang chờ executor, connection pool, tác vụ async hoặc shutdown hook. Sau khi hiểu nguyên nhân, sửa lifecycle của ứng dụng hoặc timeout phù hợp trong đợt triển khai tiếp theo.

## 13. Checklist sau shutdown

- Đã đưa node ra khỏi load balancer và chờ request đang chạy theo chính sách của hệ thống.
- Đã dừng đúng service hoặc đúng CATALINA_BASE.
- Service manager báo trạng thái stopped/inactive.
- MainPID bằng 0 hoặc PID Tomcat mục tiêu không còn tồn tại.
- Không còn tiến trình Tomcat mục tiêu giữ các listener HTTP, HTTPS, AJP, shutdown hoặc JMX.
- Nếu còn TCP entry, đã phân biệt LISTEN/ESTABLISHED/CLOSE_WAIT với TIME_WAIT.
- Nếu shutdown bị treo, đã kiểm tra log và lấy thread dump trước khi kết thúc cưỡng bức.
- JDBC pool, transaction và kết nối database đã được kiểm tra khi yêu cầu vận hành cần xác minh.
- Log cuối đã được ghi; file handle và socket của process đã được đóng khi process exit.
- File PID stale, file temp/work và session persistence được xử lý theo chính sách của instance.
- Không có tiến trình Java khác bị dừng nhầm trong quá trình kiểm tra.
- Có bằng chứng về thời điểm dừng, PID, service state và kết quả kiểm tra listener để phục vụ audit/incident review.

## 14. Kết luận

Kiểm chứng shutdown Tomcat cần nhìn ở cả cấp service, process và socket. Service báo stopped là một tín hiệu; xác nhận PID đã exit và không còn listener do instance sở hữu mới chứng minh tiến trình Tomcat standalone đã kết thúc. Các trạng thái TCP như TIME_WAIT có thể còn tồn tại sau khi process đóng socket và không có nghĩa Tomcat vẫn chạy.

Khi cần xác nhận tài nguyên đã được giải phóng, hãy phân biệt tài nguyên thuộc tiến trình với tài nguyên ở hệ thống bên ngoài. JVM exit sẽ giải phóng heap, thread, file descriptor và socket local của process; database session, transaction, file trên đĩa, session persistence hoặc job đã gửi sang hệ thống khác cần được kiểm tra theo cơ chế của chính hệ thống đó.
