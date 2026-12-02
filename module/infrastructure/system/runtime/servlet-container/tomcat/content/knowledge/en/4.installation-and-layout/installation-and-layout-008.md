# JAVA_OPTS và CATALINA_OPTS trong cơ chế script khởi động

Khi khởi chạy Apache Tomcat bằng các script chuẩn **catalina.sh** hoặc **catalina.bat**, hai biến môi trường **JAVA_OPTS** và **CATALINA_OPTS** được dùng để truyền tùy chọn cho JVM. Cả hai đều có thể chứa tham số như **-Xmx**, **-Xms**, **-XX:...** hoặc **-Dten.thuoc.tinh=gia_tri**, nhưng phạm vi lệnh sử dụng khác nhau.

Quy tắc quan trọng là: **JAVA_OPTS dành cho các lần gọi JVM của script nói chung; CATALINA_OPTS dành cho JVM chạy Tomcat ở chế độ start hoặc run.** Vì lệnh stop cũng có thể khởi chạy một JVM riêng để gửi yêu cầu dừng Tomcat, các tùy chọn heap và GC của tiến trình phục vụ thường nên đặt trong CATALINA_OPTS. Cách phân chia này giúp tiến trình dừng không phải mang theo cấu hình bộ nhớ lớn vốn chỉ cần cho server đang chạy.

Hai biến này là quy ước của script khởi chạy Tomcat, không phải tên biến chuẩn mà JVM tự động đọc. Cách chúng được áp dụng phụ thuộc script và cách dịch vụ thực sự khởi chạy Tomcat. Vì vậy cần xác minh launcher đang dùng trước khi chỉnh cấu hình.

## 1. Hai biến có vai trò gì?

### JAVA_OPTS

JAVA_OPTS chứa các tùy chọn JVM được script sử dụng trong những lệnh có gọi Java. Phạm vi thường rộng hơn tiến trình Tomcat đang phục vụ, có thể bao gồm lệnh start, run, stop và một số lệnh tiện ích tùy phiên bản script.

Những tùy chọn có thể đặt ở đây gồm:

- Thuộc tính hệ thống cần dùng chung cho các lần gọi JVM, ví dụ **-Dfile.encoding=UTF-8** nếu ứng dụng và môi trường đã thống nhất encoding.
- Tùy chọn chẩn đoán cần có ở cả những lệnh JVM liên quan.
- Các tham số runtime thật sự cần thiết cho mọi lần script khởi chạy Java.

Không nên đưa cấu hình heap lớn, GC logging hoặc các cờ hiệu năng chỉ dành cho server đang hoạt động vào JAVA_OPTS một cách mặc định. Khi script chạy lệnh stop, một JVM điều khiển có thể cũng nhận các tùy chọn đó, dù nó không xử lý traffic.

### CATALINA_OPTS

CATALINA_OPTS chứa tùy chọn JVM dành cho tiến trình Tomcat chạy server. Với script chuẩn, biến này được áp dụng cho các lệnh start và run:

- **start:** khởi chạy Tomcat ở chế độ nền theo cơ chế của script.
- **run:** chạy Tomcat ở foreground, giữ output trong terminal hoặc trong môi trường quản lý tiến trình gọi nó.

Đây thường là nơi đặt:

- Kích thước heap như **-Xms** và **-Xmx**.
- Tùy chọn garbage collector và GC logging.
- Các cờ JVM dành riêng cho workload production.
- Thuộc tính hệ thống chỉ cần trong thời gian server xử lý request.

### So sánh nhanh

| Tiêu chí | JAVA_OPTS | CATALINA_OPTS |
|---|---|---|
| Đối tượng | Các lần gọi JVM của script nói chung | JVM chạy Tomcat |
| start | Có | Có |
| run | Có | Có |
| stop | Có thể được dùng cho JVM điều khiển dừng | Không được dùng cho lệnh stop trong cơ chế chuẩn |
| Heap và GC của server | Chỉ dùng nếu thực sự muốn áp dụng cho mọi JVM của script | Vị trí thông thường |
| Thuộc tính cần cho mọi lệnh Java | Phù hợp | Không phù hợp nếu lệnh stop cũng cần thuộc tính đó |

Phạm vi chính xác của các lệnh phụ trợ có thể khác giữa phiên bản Tomcat. Hãy kiểm tra **catalina.sh** hoặc **catalina.bat** đi kèm bản Tomcat đang chạy nếu cần biết một lệnh cụ thể có sử dụng biến nào.

## 2. Script khởi động sử dụng các biến như thế nào?

Các script chuẩn tạo lệnh gọi Java và ghép các tham số JVM trước lớp main của Tomcat, thường là **org.apache.catalina.startup.Bootstrap**. Có thể hình dung thứ tự tổng quát như sau:

~~~text
java
  [JAVA_OPTS]
  [CATALINA_OPTS - tùy lệnh]
  [các thuộc tính hệ thống và classpath do script thiết lập]
  org.apache.catalina.startup.Bootstrap
  [tham số của Bootstrap: start / stop / ...]
~~~

Các tham số JVM như **-Xmx2g**, **-XX:+UseG1GC** và **-Dapp.mode=production** phải xuất hiện ở phần JVM options, tức là trước tên lớp main. Các tham số xuất hiện sau **Bootstrap** được chuyển cho chương trình Java, không còn là tùy chọn JVM.

Khi gọi:

~~~bash
bin/catalina.sh start
~~~

script khởi chạy JVM chạy Tomcat và sử dụng JAVA_OPTS cùng CATALINA_OPTS theo cơ chế của lệnh start.

Khi gọi:

~~~bash
bin/catalina.sh run
~~~

Tomcat chạy ở foreground. Đây là lựa chọn thường gặp trong container runtime hoặc khi systemd trực tiếp giám sát tiến trình. Các tùy chọn runtime trong hai biến vẫn được áp dụng theo script.

Khi gọi:

~~~bash
bin/catalina.sh stop
~~~

script có thể tạo một JVM ngắn hạn để kết nối tới Tomcat và gửi yêu cầu dừng. JAVA_OPTS có thể được dùng cho JVM này; CATALINA_OPTS được dành cho JVM chạy server nên không được dùng cho lệnh stop trong cơ chế chuẩn. Đây là lý do cấu hình heap của server nên nằm trong CATALINA_OPTS.

**startup.sh** và **shutdown.sh** thường là các wrapper gọi **catalina.sh** với start và stop. Khi chẩn đoán, nên lần theo lệnh thực sự được gọi thay vì chỉ nhìn tên shortcut.

## 3. Đặt biến ở đâu với setenv.sh và setenv.bat?

Không nên sửa trực tiếp **catalina.sh** hoặc **catalina.bat** để thêm cấu hình riêng cho môi trường. Tomcat hỗ trợ file **setenv** để tách tùy chỉnh khỏi script phân phối.

Với cài đặt có CATALINA_BASE riêng, vị trí thường được ưu tiên là:

~~~text
$CATALINA_BASE/bin/setenv.sh       (Linux / Unix)
%CATALINA_BASE%\bin\setenv.bat     (Windows)
~~~

Nếu file trong CATALINA_BASE/bin không tồn tại, script có thể tìm file tương ứng dưới CATALINA_HOME/bin. Thông thường chỉ file được tìm thấy theo cơ chế ưu tiên của script được nạp; không nên giả định hai file sẽ tự động được ghép với nhau.

CATALINA_HOME là thư mục cài đặt bộ binary Tomcat. CATALINA_BASE là thư mục cấu hình và dữ liệu của một instance. Khi có nhiều instance dùng chung một bộ binary, đặt setenv trong từng CATALINA_BASE/bin giúp mỗi instance có cấu hình JVM riêng.

### Ví dụ Linux / Unix

Tạo file setenv.sh tại đường dẫn CATALINA_BASE/bin/setenv.sh:

~~~bash
#!/bin/sh

# Thuộc tính dùng chung cho các lệnh JVM của script.
JAVA_OPTS="$JAVA_OPTS -Dfile.encoding=UTF-8"

# Tùy chọn dành cho JVM chạy Tomcat.
CATALINA_OPTS="$CATALINA_OPTS -Xms1g -Xmx2g"
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"

export JAVA_OPTS
export CATALINA_OPTS
~~~

Các giá trị 1g và 2g chỉ là ví dụ để minh họa cách truyền tham số. Hãy chọn heap theo workload, giới hạn RAM thực tế, giới hạn container/cgroup và phần bộ nhớ cần dành cho metaspace, thread stack, direct buffer, native library cùng hệ điều hành. Thư mục log phải tồn tại và tài khoản chạy Tomcat phải có quyền ghi.

Script shell nạp setenv.sh vào môi trường của tiến trình khởi chạy. Hãy giữ cú pháp tương thích với shell mà catalina.sh sử dụng, cấp quyền đọc phù hợp cho tài khoản dịch vụ và tránh phụ thuộc vào biến chỉ tồn tại trong terminal tương tác của một người dùng.

### Ví dụ Windows

Tạo file setenv.bat tại đường dẫn CATALINA_BASE\bin\setenv.bat:

~~~bat
@echo off

rem Thuoc tinh dung chung cho cac lenh JVM cua script.
set "JAVA_OPTS=%JAVA_OPTS% -Dfile.encoding=UTF-8"

rem Tuy chon danh rieng cho JVM chay Tomcat.
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms1g -Xmx2g"
set "CATALINA_OPTS=%CATALINA_OPTS% -XX:+UseG1GC"
~~~

Lệnh set với dạng "TEN=gia_tri" giúp tránh đưa khoảng trắng thừa vào cuối giá trị biến. File batch được nạp trong môi trường của script gọi nó; thay đổi này không tự động trở thành biến môi trường vĩnh viễn của Windows.

Nếu dùng đường dẫn hoặc giá trị thuộc tính có khoảng trắng, cần kiểm tra cách script batch và Java launcher xử lý quoting. Cách ghép biến dạng chuỗi đơn giản phù hợp với các tùy chọn không chứa khoảng trắng; không nên tự thêm dấu nháy quanh toàn bộ chuỗi JAVA_OPTS hoặc CATALINA_OPTS, vì có thể khiến JVM nhận sai một tham số duy nhất.

## 4. Chọn biến theo loại tham số

Hãy phân loại theo câu hỏi: tùy chọn này cần cho mọi lần JVM do script gọi, hay chỉ cần cho JVM phục vụ Tomcat?

| Loại tùy chọn | Ví dụ | Vị trí thường dùng | Lý do |
|---|---|---|---|
| Heap của server | -Xms1g -Xmx2g | CATALINA_OPTS | JVM stop không cần heap của server |
| Garbage collector | -XX:+UseG1GC | CATALINA_OPTS | Tối ưu runtime phục vụ |
| GC log | -Xlog:gc*:file=... | CATALINA_OPTS | Chỉ cần quan sát JVM server |
| Thuộc tính dùng chung | -Dfile.encoding=UTF-8 | JAVA_OPTS nếu cả lệnh phụ cũng cần; nếu chỉ server cần thì CATALINA_OPTS | Phạm vi phụ thuộc mục đích sử dụng |
| Debug server | -agentlib:jdwp=... | CATALINA_OPTS | Chỉ áp dụng cho JVM chạy Tomcat và chỉ bật có kiểm soát |
| Classpath hoặc main class | -classpath ... / Bootstrap | Do script quản lý | Không phải nội dung nên tự thêm vào hai biến |

Một tùy chọn -D không mặc nhiên phải nằm trong JAVA_OPTS. Ví dụ, -Dapp.profile=production nếu chỉ ứng dụng khi Tomcat đang chạy thì có thể nằm trong CATALINA_OPTS. Ngược lại, nếu một lệnh quản trị JVM của script cũng cần thuộc tính đó, hãy kiểm tra xem lệnh đó có nhận JAVA_OPTS không.

### Vì sao không đặt -Xmx trong JAVA_OPTS?

Giả sử Tomcat cần heap tối đa 4 GB:

~~~bash
JAVA_OPTS="-Xms2g -Xmx4g"
~~~

Khi script chạy stop, JVM điều khiển dừng cũng có thể nhận -Xms2g -Xmx4g. JVM ngắn hạn đó không cần vùng heap lớn, nhưng cấu hình có thể làm tăng áp lực bộ nhớ trong lúc Tomcat chính vẫn đang chạy.

Phân chia phù hợp hơn:

~~~bash
JAVA_OPTS="-Dfile.encoding=UTF-8"
CATALINA_OPTS="-Xms2g -Xmx4g"
~~~

Nếu file.encoding chỉ cần cho ứng dụng đang chạy, có thể đặt nó trong CATALINA_OPTS thay vì JAVA_OPTS. Ví dụ trên chỉ minh họa một thuộc tính giả định cần chung cho các lệnh Java của script.

## 5. Các tùy chọn JVM thường gặp

### 5.1. Kích thước heap

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xms1g -Xmx2g"
~~~

- **-Xms:** heap ban đầu JVM yêu cầu.
- **-Xmx:** giới hạn heap tối đa.

Heap không phải toàn bộ bộ nhớ của tiến trình Java. Ngoài heap, Tomcat còn dùng metaspace, thread stack, direct buffer, code cache và native memory. Vì vậy không đặt -Xmx bằng toàn bộ giới hạn RAM của máy hoặc container.

Việc đặt -Xms bằng -Xmx có thể phù hợp với một số workload cần heap ổn định, nhưng không phải quy tắc bắt buộc. Hãy dựa trên số liệu sử dụng heap, GC, thời gian khởi động, giới hạn bộ nhớ và khả năng co giãn của môi trường.

### 5.2. Garbage collector

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
~~~

G1 GC là lựa chọn mặc định trên nhiều bản JDK server hiện đại, nhưng không nên suy ra rằng mọi phiên bản JDK đều có cùng mặc định hoặc cùng đặc tính. Trước khi ép chọn collector, hãy kiểm tra JDK đang chạy, workload và GC log. Thay đổi collector có thể cải thiện một loại tải nhưng làm xấu latency hoặc throughput ở loại tải khác.

### 5.3. GC logging trên JDK hiện đại

Với JDK sử dụng unified logging, ví dụ:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

Tùy chọn này ghi GC log và xoay vòng theo số lượng/kích thước file. Cú pháp unified logging áp dụng cho các JDK hiện đại; với JDK cũ, cách cấu hình GC log khác. Cần xác minh phiên bản Java trước khi sao chép tùy chọn, đồng thời bảo đảm đường dẫn có thể ghi và có chính sách lưu trữ phù hợp.

### 5.4. Debug từ xa

Một ví dụ cú pháp JDWP:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005"
~~~

Tùy chọn này minh họa việc gắn debugger vào JVM. Debug port có thể cho phép điều khiển tiến trình và truy cập dữ liệu trong bộ nhớ; không công khai cổng này ra mạng không tin cậy. Chỉ bật khi cần, giới hạn địa chỉ truy cập và tắt sau khi hoàn tất điều tra.

## 6. Cách kiểm tra tùy chọn đã có hiệu lực

Việc file setenv.sh hoặc setenv.bat tồn tại không chứng minh tiến trình Tomcat thực tế đã nhận các tùy chọn. Cần xác định đúng process và kiểm tra command line hoặc trạng thái JVM.

### Linux / Unix

Tìm process Tomcat:

~~~bash
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Nếu đang dùng JDK có jcmd và có quyền attach vào JVM:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
~~~

VM.command_line giúp xem command line JVM; VM.flags cho biết các cờ JVM đang có hiệu lực, bao gồm giá trị heap. Thay <pid> bằng process ID thật. Công cụ attach có thể bị giới hạn bởi tài khoản chạy process, namespace, container hoặc chính sách bảo mật.

### Windows

Có thể lấy command line của process Java bằng PowerShell:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = 1234" |
    Select-Object -ExpandProperty CommandLine
~~~

Thay 1234 bằng PID của tiến trình Tomcat. Nếu JDK và quyền truy cập cho phép, có thể dùng jcmd <pid> VM.command_line và jcmd <pid> VM.flags tương tự Linux.

Không chia sẻ nguyên command line hoặc toàn bộ system properties nếu chúng có thể chứa secret, token hay thông tin kết nối. Một số thuộc tính ứng dụng nhạy cảm có thể xuất hiện trong tham số -D.

### Kiểm tra theo từng lệnh

Nếu nghi ngờ stop nhận nhầm heap options, hãy quan sát cả tiến trình Tomcat và JVM ngắn hạn trong lúc dừng. Nếu dùng systemd hoặc service wrapper, hãy kiểm tra command line của tiến trình thật và cấu hình service thay vì chỉ đọc biến trong terminal.

## 7. Khi chạy Tomcat như một service

Không phải mọi cách triển khai đều khởi chạy Tomcat qua catalina.sh hoặc catalina.bat. Điều này rất quan trọng khi cấu hình JVM options.

### systemd trên Linux

Một service có thể gọi trực tiếp catalina.sh run, ví dụ:

~~~ini
[Service]
Type=simple
User=tomcat
Group=tomcat
Environment="CATALINA_HOME=/opt/tomcat"
Environment="CATALINA_BASE=/srv/tomcat"
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
~~~

Với cách gọi script này, setenv.sh có thể được nạp theo cơ chế của catalina.sh. Nếu service dùng EnvironmentFile, các biến có thể được đặt ở file môi trường rồi truyền vào script. Cần xem unit thực tế, drop-in override và quyền truy cập file của user dịch vụ.

Một unit khác có thể gọi java trực tiếp, dùng script đóng gói của Linux distribution hoặc một wrapper riêng. Khi đó JAVA_OPTS/CATALINA_OPTS chỉ có tác dụng nếu launcher đó chủ động đọc và ghép chúng. Không được giả định rằng JVM tự hiểu hai biến này.

### Windows Service

Tomcat trên Windows có thể chạy thông qua service wrapper như Apache Commons Daemon (procrun). Trong trường hợp này, các JVM options có thể được lưu trong cấu hình của Windows service thay vì lấy từ setenv.bat của catalina.bat.

Hãy xác minh cách service được cài đặt và cấu hình: service executable, wrapper, đường dẫn JVM, Java options và tham số khởi chạy. Nếu service được quản lý bằng công cụ cấu hình của wrapper, hãy cập nhật options ở đúng nơi mà wrapper sử dụng. Việc chạy catalina.bat run trong terminal có thể nhận cấu hình khác với service đang chạy.

### Container và orchestration

Trong Docker hoặc Kubernetes, entrypoint có thể gọi catalina.sh run, vì vậy setenv.sh có thể được sử dụng. Một image khác có thể dùng script riêng hoặc đặt JVM options qua biến môi trường theo quy ước của image. Hãy đọc entrypoint/CMD và tài liệu của image đang triển khai.

Không nên cấu hình heap chỉ dựa trên tổng RAM của node. Cần tính đến memory limit của container, native memory, sidecar và các tiến trình khác. Nếu JVM chạy trong container, xác minh JDK có nhận biết cgroup memory limit và các cờ container support tương ứng.

## 8. Những lỗi cấu hình thường gặp

**Đặt heap trong JAVA_OPTS.** JVM chạy lệnh stop cũng có thể nhận heap đó, làm tăng áp lực bộ nhớ không cần thiết. Chuyển các cờ runtime server sang CATALINA_OPTS.

**Sửa nhầm file setenv.** Instance có CATALINA_BASE riêng thường ưu tiên CATALINA_BASE/bin/setenv. Sửa file dưới CATALINA_HOME/bin có thể không ảnh hưởng instance đang chạy.

**Cho rằng biến môi trường tự động áp dụng cho JVM.** JAVA_OPTS và CATALINA_OPTS chỉ có tác dụng khi launcher đọc chúng. Chạy Java trực tiếp không tự động sử dụng hai biến này.

**Chạy terminal thành công nhưng service không nhận cấu hình.** Terminal có thể có biến môi trường, user, working directory và Java khác với service manager. Kiểm tra launcher và môi trường của service.

**Ghi đè toàn bộ giá trị đã có.** Một script hoặc môi trường có thể đã thiết lập options cần thiết. Khi bổ sung, cân nhắc nối thêm vào biến hiện tại thay vì thay thế toàn bộ.

**Định nghĩa cùng một option nhiều lần.** Nhiều giá trị -Xmx, GC collector hoặc -D trùng lặp khiến cấu hình khó hiểu và phụ thuộc thứ tự. Duy trì một nguồn cấu hình rõ ràng và loại bỏ option cũ.

**Quoting sai.** Các script thường truyền biến dưới dạng danh sách tham số được tách theo khoảng trắng. Một giá trị chứa dấu cách có thể bị tách thành nhiều argument nếu không được xử lý đúng. Ưu tiên giá trị không có khoảng trắng hoặc kiểm thử quoting theo đúng shell và phiên bản script.

**Dùng option không tương thích JDK.** Ví dụ unified GC logging chỉ có trên JDK hiện đại; một số cờ JVM cũ đã bị loại bỏ hoặc thay đổi. Kiểm tra java -version và xác nhận option trên đúng runtime trước khi áp dụng production.

**Đặt secret trong -D.** JVM command line có thể được nhìn thấy bởi tài khoản hoặc công cụ quản trị có quyền phù hợp. Không dùng JAVA_OPTS hay CATALINA_OPTS làm kho lưu mật khẩu hoặc token.

## 9. Quy trình cấu hình an toàn

1. Xác định phiên bản Tomcat, JDK, CATALINA_HOME, CATALINA_BASE và lệnh khởi chạy thật.
2. Xác định option cần cho mọi lệnh JVM hay chỉ cho JVM phục vụ Tomcat.
3. Đặt tùy chọn chung vào JAVA_OPTS; đặt heap, GC và cờ runtime server vào CATALINA_OPTS.
4. Với script chuẩn, dùng đúng file setenv.sh hoặc setenv.bat theo instance.
5. Nếu chạy qua systemd, Windows Service hoặc container entrypoint, xác minh launcher có đọc file/biến đó không.
6. Kiểm tra cú pháp shell/batch, quyền đọc file, quyền ghi log và tương thích với JDK.
7. Khởi chạy trong môi trường kiểm thử hoặc theo quy trình rollout phù hợp.
8. Dùng jcmd, command line hoặc công cụ service để xác nhận JVM thật đã nhận option.
9. Kiểm tra log khởi động, heap, GC và khả năng dừng Tomcat bình thường.
10. Ghi lại nguồn cấu hình và người chịu trách nhiệm để lần vận hành sau không tạo option trùng lặp.

## Kết luận

JAVA_OPTS và CATALINA_OPTS đều truyền tham số JVM qua script khởi động Tomcat, nhưng khác nhau ở phạm vi sử dụng. JAVA_OPTS dành cho các lần gọi JVM của script nói chung, trong khi CATALINA_OPTS dành cho JVM chạy Tomcat ở chế độ start hoặc run. Vì lệnh stop có thể dùng một JVM riêng, heap và GC của server thường nên đặt trong CATALINA_OPTS. Hãy cấu hình qua setenv.sh/setenv.bat đúng CATALINA_BASE, xác minh service thực sự dùng launcher đó và kiểm tra command line của JVM đang chạy trước khi kết luận cấu hình đã có hiệu lực.
