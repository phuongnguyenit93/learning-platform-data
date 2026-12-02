# Quản lý lịch vá lỗi và bằng chứng phiên bản đang chạy

## 1. Mục tiêu và vấn đề vận hành

Trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, người học vận hành Apache Tomcat như servlet container cho ứng dụng web Java: connector, vòng đời servlet, classloader, triển khai WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài thuộc chương **Nâng cấp và bảo trì** này hướng dẫn tổ chức lịch vá lỗi và chứng minh từng node thực sự đang chạy phiên bản Tomcat/Java đã được phê duyệt.

Một hệ thống có thể đã tải Tomcat mới về máy nhưng tiến trình vẫn chạy từ thư mục cũ. Một node có thể được vá thành công nhưng load balancer vẫn gửi traffic tới node khác chưa cập nhật. Lệnh `java -version` trong terminal có thể hiển thị JDK khác với JVM mà service Tomcat đang dùng. Nếu báo cáo chỉ ghi “đã nâng cấp Tomcat” mà không có PID, instance, phiên bản runtime, artifact và thời điểm xác minh, nhóm vận hành không thể chứng minh bản vá đã có hiệu lực.

Sau bài học, bạn có thể:

- Xây dựng lịch theo dõi advisory và cửa sổ vá cho Tomcat, Java và thư viện ứng dụng.
- Phân biệt bản vá bảo mật, bản sửa lỗi và nâng cấp có thay đổi tương thích.
- Ưu tiên bản vá theo mức độ ảnh hưởng, khả năng khai thác và phạm vi phơi nhiễm.
- Thu thập bằng chứng Tomcat và Java từ đúng tiến trình, container và node đang phục vụ.
- Xác minh nguồn gốc, chữ ký, checksum và phiên bản của artifact.
- Tổ chức triển khai canary/rolling, kiểm thử, rollback và lưu vết kiểm toán.

## 2. Phạm vi bản vá: Tomcat, Java và dependency

Một ứng dụng chạy trên Tomcat thường phụ thuộc vào nhiều lớp phần mềm. Không nên gom tất cả vào một dòng “Tomcat patch”:

| Lớp | Ví dụ | Nguồn thông tin cần theo dõi |
| --- | --- | --- |
| Servlet container | Apache Tomcat 9.0.x, 10.1.x, 11.0.x | Tomcat security page, release notes, download page |
| Java runtime | Oracle JDK, Eclipse Temurin, Amazon Corretto, Microsoft Build of OpenJDK, Azul Zulu | Security advisory và lịch cập nhật của đúng vendor |
| Native component | Tomcat Native, APR, OpenSSL, connector native | Advisory và release notes của từng thành phần |
| Framework | Spring Framework/Spring Boot, Jakarta libraries | Security advisory và compatibility matrix của vendor |
| Dependency ứng dụng | JDBC driver, logging, JSON, XML, authentication, compression | SBOM, dependency scanner, advisory của dự án |
| Hệ điều hành và image | Linux distribution, Windows Server, container base image | Kênh bảo mật của OS/image vendor |
| Hạ tầng | Reverse proxy, load balancer, TLS termination, monitoring agent | Advisory và lịch bảo trì của nhà cung cấp |

Một CVE có thể ảnh hưởng trực tiếp Tomcat, Java runtime, thư viện được WAR đóng gói hoặc native library. Vá Tomcat không tự vá JDK hay dependency ứng dụng. Ngược lại, cập nhật JDK cũng không tự nâng Tomcat. Mỗi thành phần cần owner, phiên bản hiện tại, phiên bản mục tiêu, nguồn hỗ trợ và bằng chứng riêng.

Cần phân biệt:

- **Security patch:** khắc phục lỗ hổng bảo mật đã được công bố hoặc xác định nội bộ.
- **Bug-fix patch:** sửa lỗi vận hành, crash, leak, protocol hoặc hành vi sai.
- **Maintenance update:** cập nhật trong cùng nhánh để nhận các sửa lỗi tích lũy và cải thiện tương thích.
- **Major upgrade:** thay đổi nhánh lớn có thể làm thay đổi Java tối thiểu, Servlet API, namespace hoặc cấu hình.

Một bản phát hành có thể đồng thời chứa nhiều loại sửa lỗi. Hãy đọc changelog/release notes và security advisory thay vì chỉ nhìn số patch.

## 3. Theo dõi nguồn thông tin chính thức

### 3.1. Apache Tomcat

Apache công bố danh sách lỗ hổng đã sửa theo từng nhánh Tomcat được hỗ trợ. Khi đánh giá một CVE, đối chiếu:

1. Nhánh Tomcat có bị ảnh hưởng không?
2. Phiên bản nào được nêu là bị ảnh hưởng?
3. Phiên bản nào đã chứa bản sửa?
4. Điều kiện khai thác có hiện diện trong cấu hình của hệ thống không?
5. Có workaround chính thức trong lúc chưa thể nâng cấp không?
6. Nhánh hiện tại còn được hỗ trợ không?

Apache lưu ý rằng, ngoại trừ trường hợp hiếm, dự án không cung cấp binary patch riêng cho từng lỗ hổng. Để nhận bản sửa, người dùng thường cần nâng lên một phiên bản Tomcat đã chứa fix. Vì vậy quy trình phải theo dõi **bản phát hành có fix**, không chờ một file vá nhỏ gắn vào bản binary đang chạy.

Nguồn theo dõi:

- [Apache Tomcat Security](https://tomcat.apache.org/security.html)
- [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) — thay bằng trang download của nhánh đang dùng.
- [Apache Tomcat Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html) — kiểm tra changelog đúng nhánh.
- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — khi thay đổi minor/major có tác động cấu hình hoặc API.

Không coi mọi CVE có chữ “Tomcat” trong tiêu đề là ảnh hưởng tới mọi cấu hình. Đọc điều kiện và phạm vi ảnh hưởng trong advisory. Tuy nhiên, cũng không loại bỏ một CVE chỉ vì tính năng liên quan đang bị tắt nếu chưa xác minh cấu hình, đường truy cập và các thành phần dùng chung.

### 3.2. Java runtime

Lịch phát hành Java phụ thuộc nhà cung cấp và loại bản phân phối. Một tổ chức có thể sử dụng Oracle JDK ở một số node, Temurin ở CI và một bản OpenJDK do Linux vendor đóng gói ở production. Cần theo dõi đúng vendor, phiên bản major, update/build, kiến trúc và chính sách hỗ trợ của từng loại.

Ví dụ cụ thể: Oracle công bố Critical Patch Updates (CPU) theo quý, thường vào thứ Ba tuần thứ ba của tháng 1, 4, 7 và 10. Oracle cũng đã triển khai Critical Security Patch Updates (CSPU) theo lịch hàng tháng cho một số sản phẩm từ năm 2026. Theo thông báo cập nhật ngày 24/11/2026, Oracle dự kiến năm 2027 có các CSPU vào 16/02, 18/05, 15/06, 17/08, 16/11 và 14/12, bên cạnh các CPU ngày 19/01, 20/04, 20/07 và 19/10. Đây là lịch của Oracle; không áp dụng mặc định cho mọi nhà cung cấp Java.

Tham khảo [Oracle — Transitioning Java to more frequent security updates](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates) và [Oracle Security Fixing Policies](https://www.oracle.com/corporate/security-practices/assurance/vulnerability/security-fixing/). Với Temurin, Corretto, Zulu hoặc JDK do OS cung cấp, hãy dùng advisory, release notes và support policy của đúng vendor.

### 3.3. Không phụ thuộc một lịch cố định

Một lịch quý giúp dành trước cửa sổ bảo trì, nhưng không thể thay thế việc theo dõi advisory liên tục. Lỗ hổng đang bị khai thác hoặc bản vá khẩn cấp có thể xuất hiện giữa hai cửa sổ định kỳ. Ngược lại, không phải mọi patch release đều cần triển khai ngay lập tức vào production mà không qua kiểm thử.

Quy tắc vận hành nên là:

- Theo dõi advisory liên tục hoặc tự động; có người chịu trách nhiệm rà soát.
- Duy trì cửa sổ bảo trì định kỳ theo chính sách tổ chức.
- Mở luồng xử lý khẩn cấp khi có lỗ hổng nghiêm trọng, exploit thực tế hoặc yêu cầu từ cơ quan bảo mật.
- Không bỏ qua các bản cập nhật tích lũy của nhánh đang được hỗ trợ.
- Ghi lại lý do trì hoãn, biện pháp giảm thiểu và hạn xử lý mới.

## 4. Xây dựng lịch vá có mức ưu tiên và SLA

Lịch vá là lịch công việc có chủ sở hữu, thời hạn, trạng thái và bằng chứng. Ví dụ dưới đây là **mẫu chính sách nội bộ để nhóm điều chỉnh**, không phải SLA bắt buộc của Apache hay Oracle:

| Mức ưu tiên | Ví dụ điều kiện | Hành động mẫu | Bằng chứng cần có |
| --- | --- | --- | --- |
| Khẩn cấp | Có khai thác thực tế, lỗ hổng ảnh hưởng trực tiếp dịch vụ Internet-facing hoặc rủi ro dữ liệu cao | Đánh giá ngay; áp dụng workaround/giới hạn truy cập và triển khai bản sửa trong 24–72 giờ nếu khả thi | Advisory, quyết định incident, phê duyệt, kết quả canary |
| Cao | CVSS cao, thành phần phơi nhiễm, có PoC đáng tin cậy hoặc cấu hình dễ khai thác | Đánh giá trong ngày làm việc; triển khai trong cửa sổ ngắn, ví dụ 7 ngày | CVE mapping, test report, rollout status |
| Trung bình | Có ảnh hưởng nhưng cần điều kiện khai thác hạn chế hoặc có kiểm soát bù trừ | Gom vào cửa sổ bảo trì kế tiếp, ví dụ trong 30 ngày | Risk assessment, change ticket, smoke test |
| Thấp | Lỗi không ảnh hưởng cấu hình/luồng đang sử dụng hoặc cải tiến bảo trì | Lập kế hoạch theo chu kỳ, theo dõi khi có bản tích lũy | Release note, inventory, lịch bảo trì |

Số ngày trong bảng là ví dụ. Tổ chức cần xác định SLA riêng theo yêu cầu pháp lý, hợp đồng, phân loại dữ liệu, mức độ phơi nhiễm và năng lực triển khai. Nếu chưa thể vá đúng hạn, hồ sơ phải ghi người chấp nhận rủi ro, lý do, biện pháp bù trừ, ngày hết hạn của ngoại lệ và ngày đánh giá lại.

### 4.1. Chấm điểm rủi ro theo bối cảnh

Không chỉ sắp xếp theo CVSS. Một lỗ hổng điểm cao nhưng chỉ tác động tính năng không được bật có thể có mức ưu tiên khác một lỗi điểm thấp hơn nhưng nằm trên endpoint public và có exploit đang hoạt động. Đánh giá ít nhất:

- **Mức độ kỹ thuật:** CVSS, loại ảnh hưởng (RCE, bypass auth, DoS, information disclosure).
- **Khả năng khai thác:** exploit công khai, dấu hiệu khai thác thực tế, điều kiện cần.
- **Phơi nhiễm:** Internet-facing, nội bộ, chỉ localhost, sau WAF/VPN.
- **Cấu hình:** connector/tính năng bị ảnh hưởng có bật không; ứng dụng có dùng API liên quan không.
- **Tác động nghiệp vụ:** dữ liệu, tính sẵn sàng, khách hàng, yêu cầu pháp lý.
- **Biện pháp giảm thiểu:** firewall, reverse proxy, tắt tính năng, giới hạn truy cập, rule phát hiện.
- **Khả năng sửa:** có bản vá, cần đổi major, cần nâng framework hoặc migration namespace không.

Workaround chỉ là biện pháp tạm thời. Ghi rõ điều kiện áp dụng và cách xác minh hiệu quả; không coi việc thêm một rule WAF là thay thế vĩnh viễn cho bản sửa upstream.

### 4.2. Lịch vận hành mẫu

Một chu kỳ tham khảo:

| Thời điểm | Hoạt động | Người chịu trách nhiệm |
| --- | --- | --- |
| Hàng tuần | Rà advisory Tomcat/JDK/framework/OS; đối chiếu inventory và CVE | Platform/Security |
| Khi có advisory mới | Phân tích ảnh hưởng, ưu tiên, workaround và hạn xử lý | Security + service owner |
| Hàng tháng | Chốt patch backlog, chọn bản mục tiêu, chuẩn bị test và cửa sổ | Platform + QA |
| Trước bảo trì | Xác minh artifact, backup cấu hình, kiểm tra rollback và thông báo vận hành | Release owner |
| Trong cửa sổ | Canary/rolling, smoke/regression, theo dõi metric và log | SRE/Operations |
| Sau bảo trì | Thu runtime evidence, cập nhật inventory/SBOM, đóng change record | Service owner |
| Hàng quý | Rà EOL, ngoại lệ, độ trễ vá và độ chính xác của inventory | Architecture/Security |

Không chờ đến cuộc họp hàng tuần mới xử lý một advisory khẩn cấp. Kênh khẩn cấp phải kích hoạt ngay theo chính sách incident.

## 5. Quản lý inventory để biết cần vá cái gì

### 5.1. Inventory theo instance, không chỉ theo ứng dụng

Một ứng dụng có thể chạy ở nhiều node, nhiều container image, nhiều môi trường và nhiều Java runtime. Mỗi bản ghi nên đại diện cho một instance có thể được vá và xác minh riêng.

Các trường inventory nên có:

| Trường | Ví dụ nội dung |
| --- | --- |
| Service/application | orders-api |
| Environment | production, staging |
| Node identity | hostname, VM ID, Kubernetes cluster/namespace/pod |
| Runtime instance | Tomcat instance name, service unit, container ID |
| Tomcat | major/minor/patch, source package hoặc image |
| Java | vendor, major, update/build, java.home |
| CATALINA_HOME | Đường dẫn binary Tomcat |
| CATALINA_BASE | Đường dẫn cấu hình và dữ liệu instance |
| Artifact | WAR version, checksum, build ID |
| Image | Immutable image digest, không chỉ tag |
| Support status | Supported/EOL/unknown |
| Last verified | Timestamp UTC và nguồn bằng chứng |
| Patch state | Current, pending, failed, exception |
| Owner | Team/service owner và người xử lý |

Một bản ghi “ứng dụng Orders dùng Tomcat 10.1” không đủ khi một node vẫn chạy 10.1 patch cũ. Inventory phải cho phép lọc theo từng node, instance, PID hoặc image digest.

### 5.2. Kết hợp SBOM và CVE inventory

SBOM mô tả thành phần phần mềm trong artifact, ví dụ JAR ứng dụng, thư viện logging, JDBC driver và framework. SBOM không tự chứng minh thành phần nào đang được nạp vào JVM; nó cần được gắn với checksum/release ID và đối chiếu với artifact triển khai.

Đối với Tomcat, lưu thông tin binary/container image, các JAR trong `lib`, native component và cấu hình liên quan. Đối với Java, ghi vendor và build runtime. Với ứng dụng, quét dependency trực tiếp và gián tiếp, sau đó đối chiếu advisory. Tránh dùng tên package chung chung khi có nhiều bản phân phối cùng tên nhưng support policy khác nhau.

## 6. Xác minh phiên bản Tomcat thực sự đang chạy

Đây là phần quan trọng nhất của bằng chứng sau vá: phải xác định đúng tiến trình đang phục vụ traffic.

### 6.1. Đọc thông tin startup của đúng instance

Khi Tomcat khởi động, log thường ghi thông tin như:

~~~text
Server version name: Apache Tomcat/10.1.x
Server built:        ...
Server number:       ...
OS Name:             ...
OS Version:          ...
Architecture:        ...
Java Home:           ...
JVM Version:         ...
JVM Vendor:          ...
CATALINA_HOME:       ...
CATALINA_BASE:       ...
~~~

Tìm các dòng này trong log của lần startup mới nhất, đồng thời gắn chúng với node, PID, thời gian và service/container. Đường dẫn log phụ thuộc `CATALINA_BASE`, systemd, Windows service wrapper hoặc cấu hình container.

### 6.2. Dùng version script để kiểm tra bộ cài đặt

Trên Linux/Unix:

~~~bash
# Chạy trong môi trường của đúng instance.
$CATALINA_HOME/bin/version.sh
~~~

Trên Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\version.bat"
~~~

Các script này hiển thị thông tin của bộ cài đặt theo môi trường mà lệnh nhận được. Chúng hữu ích khi kiểm tra artifact trước khi khởi động, nhưng nếu chạy từ một shell có `CATALINA_HOME` khác, kết quả không chứng minh PID production đang dùng đúng thư mục đó. Ghi rõ đường dẫn và môi trường chạy lệnh.

### 6.3. Lấy thông tin từ PID của JVM đang chạy

Nếu JDK tools có sẵn và quyền cho phép, tìm PID của Tomcat rồi dùng `jcmd`:

~~~bash
# Liệt kê JVM mà user hiện tại có quyền nhìn thấy.
jcmd -l

# Thay PID bằng PID của đúng tiến trình Tomcat.
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Trong output `VM.system_properties`, các trường thường hữu ích gồm `java.version`, `java.runtime.version`, `java.vendor`, `java.home`, `os.arch`, `catalina.home` và `catalina.base` nếu được đặt trong JVM. Không xuất toàn bộ system properties vào ticket hoặc chat công khai vì có thể chứa thông tin nhạy cảm. Chỉ trích các trường cần thiết và che đường dẫn/giá trị nhạy cảm nếu chính sách yêu cầu.

`jcmd` xác minh JVM được chọn qua PID. Nó không tự xác minh Tomcat patch nếu Tomcat version chỉ nằm trong JAR đã nạp; hãy kết hợp startup log, Tomcat Manager/JMX hoặc nguồn runtime tương ứng. Nếu tiến trình đã được thay JAR trên đĩa nhưng chưa restart, PID cũ có thể vẫn đang giữ class đã nạp từ phiên bản trước.

### 6.4. Kiểm tra service và command line

Trên Linux:

~~~bash
systemctl status tomcat --no-pager
systemctl show tomcat -p MainPID -p ExecStart
ps -fp <PID_TOMCAT>
readlink -f /proc/<PID_TOMCAT>/exe
~~~

Tên unit có thể khác. Một số service wrapper fork tiến trình, nên `MainPID` có thể không phải JVM cuối cùng; xác minh bằng `ps`, cây tiến trình hoặc công cụ quản lý service. Đường dẫn `/proc/<PID>/exe` cho biết executable Java thực tế nhưng không trực tiếp chỉ ra phiên bản Tomcat.

Trên Windows, dùng Services/Process Explorer hoặc PowerShell để tìm tiến trình Java, command line, executable path và service wrapper. Nếu có nhiều Tomcat service trên cùng máy, ghi lại cổng, service name, PID và `CATALINA_BASE` tương ứng; không chỉ ghi hostname.

### 6.5. Xác minh qua Tomcat Manager/JMX

Nếu đã bật Tomcat Manager hoặc JMX trong mạng quản trị được bảo vệ, có thể kiểm tra trạng thái context, connector và các MBean liên quan. Manager hữu ích để xác nhận context đang running; JMX có thể cung cấp thông tin runtime tùy phiên bản và cấu hình.

Không mở Manager/JMX công khai để thu thập bằng chứng. Chỉ cấp quyền đọc tối thiểu và không đưa thông tin xác thực vào shell history. Kết quả Manager báo context running không thay thế việc lấy version của PID hoặc gọi health endpoint.

## 7. Xác minh phiên bản Java thực sự của Tomcat

### 7.1. Đừng dựa riêng vào java -version

Lệnh:

~~~bash
java -version
~~~

chỉ chạy executable `java` được tìm thấy qua PATH của shell. Service có thể đặt `JAVA_HOME`, `JRE_HOME`, đường dẫn executable riêng hoặc dùng Java bên trong container. Vì vậy output trên máy quản trị có thể khác JVM đang chạy Tomcat.

Ưu tiên bằng chứng từ PID:

~~~bash
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Đối chiếu ít nhất:

- `java.version` — phiên bản Java được báo bởi runtime.
- `java.runtime.version` — phiên bản/build runtime đầy đủ khi có.
- `java.vendor` — nhà cung cấp.
- `java.home` — thư mục runtime.
- `os.arch` — kiến trúc tiến trình.
- Thời gian khởi động/PID — giúp gắn kết quả với lần restart sau khi vá.

Nếu JDK tools không có trong image production, dùng startup log, JMX đã bảo vệ, metadata runtime do agent tin cậy thu thập hoặc công cụ inventory của nền tảng. Đừng cài JDK đầy đủ vào production chỉ để chạy `jcmd` nếu điều đó trái chuẩn image.

### 7.2. Trường hợp container/Kubernetes

Với container, tag như `tomcat:10.1` có thể trỏ tới image khác nhau theo thời gian. Ghi immutable image digest, pod UID, container ID, node, deployment revision và thời điểm start. Khi rolling update, phải xác minh **tất cả replica** đã chạy digest mới; không chỉ kiểm tra Deployment spec hoặc một pod.

Nếu có JDK tools trong container, kiểm tra PID JVM bên trong container (thường PID 1 nhưng không được mặc định):

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod orders-xxxxx -n production
kubectl exec -n production orders-xxxxx -- jcmd -l
~~~

Sau khi xác định PID:

~~~bash
kubectl exec -n production orders-xxxxx -- \
  jcmd <PID_TOMCAT> VM.version
~~~

Tên namespace, pod và container ở trên chỉ là ví dụ. Với pod nhiều container, phải chỉ rõ container chứa Tomcat. Nếu PID namespace được chia sẻ hoặc process không phải PID 1, xác minh từ danh sách process trong đúng container.

Không xem tag image hoặc manifest là bằng chứng duy nhất của runtime. Manifest cho biết điều mong muốn; process/JVM, image digest và startup evidence cho biết điều đang chạy. Nếu pod cũ còn tồn tại trong rollout, inventory cần giữ trạng thái của nó cho tới khi bị loại khỏi traffic.

## 8. Xác minh nguồn gốc artifact và tính toàn vẹn

### 8.1. Kiểm tra checksum và chữ ký

Các bản phát hành Apache chính thức có OpenPGP signature và checksum. SHA-256/SHA-512 giúp phát hiện file tải xuống sai hoặc bị thay đổi; chữ ký số giúp xác minh file được ký bởi khóa phát hành tin cậy. Checksum lấy từ cùng một nguồn không xác thực nguồn gốc nếu chính nguồn đó bị thay đổi.

Ví dụ kiểm tra SHA-512 trên Linux:

~~~bash
sha512sum apache-tomcat-10.1.x.tar.gz
~~~

Trên Windows:

~~~powershell
Get-FileHash .\apache-tomcat-10.1.x.zip -Algorithm SHA512
~~~

So sánh kết quả với checksum được công bố trên trang phân phối chính thức. Nếu xác minh PGP, tải file `.asc` và `KEYS` từ nguồn Apache chính thức, xác thực khóa release manager theo hướng dẫn tổ chức, rồi kiểm tra:

~~~bash
gpg --verify apache-tomcat-10.1.x.tar.gz.asc apache-tomcat-10.1.x.tar.gz
~~~

Tên file ở ví dụ chỉ minh họa. Dùng đúng file, signature và KEYS của release cần triển khai. Hướng dẫn chính thức: [Verifying Apache Software Foundation Releases](https://www.apache.org/info/verification.html).

### 8.2. Lưu bằng chứng artifact đã deploy

Mỗi release nên có manifest tối thiểu:

~~~text
release_id: orders-2026.11.28.3
tomcat_distribution: apache-tomcat-10.1.x
tomcat_sha512: <sha512>
java_vendor: <vendor>
java_runtime: <runtime-version>
application_artifact: orders.war
application_sha256: <sha256>
container_image_digest: <sha256 digest or N/A>
build_id: <CI build identifier>
deployed_at_utc: <timestamp>
target_nodes: <node list>
change_ticket: <change identifier>
~~~

Không dùng placeholder trong manifest thật; điền dữ liệu lấy từ pipeline và runtime. Nếu triển khai bằng package manager, lưu package name, repository, version, package signature và transaction ID. Nếu dùng container, lưu image digest và provenance; tag dễ thay đổi nên không đủ để tái tạo release.

Hash của WAR trên máy build không tự chứng minh WAR đang được phục vụ. Cần đối chiếu checksum artifact đã đưa lên từng node hoặc image digest, sau đó xác nhận tiến trình đã khởi động từ bản đó. Với file được mount hoặc thay thế tại chỗ, phải ghi rõ thời điểm mount và restart.

## 9. Quy trình vá lỗi từ advisory đến production

~~~mermaid
flowchart TD
  A["Nhận advisory / release mới"] --> B["Đối chiếu inventory, CVE và exposure"]
  B --> C{"Có bản sửa hoặc workaround phù hợp?"}
  C -- Không --> D["Đánh giá rủi ro, biện pháp bù trừ, theo dõi"]
  C -- Có --> E["Chọn phiên bản mục tiêu và kiểm tra integrity"]
  E --> F["Build image/artifact, test trong staging"]
  F --> G{"Smoke + regression + security test đạt?"}
  G -- Không --> H["Dừng rollout, phân tích, sửa hoặc rollback"]
  G -- Có --> I["Canary / rolling theo từng node"]
  I --> J["Thu runtime evidence, health, log, metrics"]
  J --> K{"Tất cả node đạt?"}
  K -- Không --> H
  K -- Có --> L["Cập nhật inventory, change record, lịch vá"]
~~~

### Bước 1 — Ghi nhận advisory

Lưu mã CVE/advisory, ngày công bố, thành phần bị ảnh hưởng, phiên bản bị ảnh hưởng, phiên bản có fix, điều kiện khai thác, CVSS nếu có, exploit status và nguồn chính thức. Liên kết advisory với asset inventory để tìm mọi node, image, WAR hoặc dependency có liên quan.

### Bước 2 — Đánh giá ảnh hưởng và thời hạn

Xác định service có dùng thành phần/tính năng bị ảnh hưởng không, đường truy cập và mức phơi nhiễm, dữ liệu có thể bị tác động và biện pháp giảm thiểu. Gán mức ưu tiên theo chính sách SLA. Nếu chưa có bản sửa, ghi workaround và ngày đánh giá lại.

### Bước 3 — Chọn target có fix

Đọc security page, changelog và migration notes. Chọn phiên bản có chứa bản sửa, còn hỗ trợ và tương thích với Java/Servlet/framework. Với Tomcat, bản sửa bảo mật thường nằm trong một release mới của nhánh; không chờ một binary patch riêng nếu dự án không phát hành loại patch đó.

### Bước 4 — Tải và xác minh artifact

Tải từ nguồn chính thức hoặc repository nội bộ đã mirror. Kiểm tra chữ ký/checksum, scan image và dependency, xác nhận build ID, SBOM, cấu hình và package provenance. Không đưa một binary chưa xác minh vào production chỉ vì tên file có số phiên bản mong muốn.

### Bước 5 — Kiểm thử staging

Dùng dữ liệu không nhạy cảm và cấu hình gần production. Kiểm tra startup, deploy WAR, health/readiness, authentication, session, JNDI/JDBC, TLS, proxy, logging, metrics, shutdown, tải và chức năng nghiệp vụ chính. Chạy cả test cho tính năng/connector có thay đổi trong release note.

### Bước 6 — Canary hoặc rolling deployment

Triển khai một node/canary trước. Kiểm tra request đi trực tiếp đến node đó và qua load balancer. Chỉ mở rộng khi log, metric và response đạt tiêu chí. Trong rolling update, drain node khỏi traffic trước khi dừng; xác minh node đã trở lại healthy trước khi chuyển sang node kế tiếp.

### Bước 7 — Xác minh và đóng change

Thu thập bằng chứng Tomcat/Java từ PID mới, checksum/image digest, startup time, context, health endpoint, log và metric. Đối chiếu với danh sách node dự kiến. Cập nhật inventory, SBOM/CVE status, change ticket, ngoại lệ còn mở và ngày vá tiếp theo.

## 10. Lập kế hoạch rollback và tránh quay lại bản dễ tổn thương

Rollback là một phần của kế hoạch vá, nhưng không nên tự động quay về bản Tomcat/JDK có lỗ hổng vừa được xử lý. Nếu bản mới gây lỗi, đánh giá:

- Có thể rollback **ứng dụng WAR** trong khi giữ Tomcat/Java đã vá không?
- Lỗi có thể xử lý bằng cấu hình tương thích hoặc feature flag không?
- Có thể chuyển traffic sang node đã được xác minh không?
- Nếu buộc phải chạy lại bản dễ tổn thương, có thể cô lập mạng, tắt tính năng bị ảnh hưởng, giới hạn nguồn truy cập và đặt thời hạn cực ngắn không?
- Ai có quyền chấp nhận rủi ro và quyết định thời điểm gỡ biện pháp tạm?

Lưu lại image/package/artifact trước và sau, config snapshot, schema compatibility, session impact, thời gian drain và lệnh rollback đã thử. Với major upgrade có thể thay đổi cấu hình hoặc dữ liệu, cần kiểm thử rollback trước production. Nếu migration dữ liệu không đảo ngược được, rollback có thể cần phục hồi snapshot hoặc triển khai phiên bản ứng dụng tương thích với schema mới.

Không xóa bản cũ trước khi kết thúc thời gian xác minh, nhưng phải kiểm soát để binary EOL không vô tình được đưa lại vào traffic. Khi rollback bảo mật là bắt buộc, change record phải ghi lý do, biện pháp bù trừ, người phê duyệt và ngày loại bỏ.

## 11. Bộ bằng chứng phiên bản sau mỗi lần vá

Một bản ghi hoàn tất nên trả lời được câu hỏi **node nào, tiến trình nào, đang chạy binary nào, được khởi động khi nào và đã qua kiểm tra gì**.

| Nhóm bằng chứng | Nội dung tối thiểu | Nguồn |
| --- | --- | --- |
| Định danh node | Host/VM, cluster, namespace, pod, container ID | CMDB/orchestrator |
| Định danh process | PID, parent/service, start time | systemd/Windows/container process |
| Tomcat | Server version, build, home/base, startup log | Catalina log, Manager/JMX, process config |
| Java | version, runtime version, vendor, java.home, architecture | jcmd PID hoặc JVM startup log |
| Artifact | Tomcat package/image digest, WAR checksum, build ID | Package manager, registry, CI, node |
| Integrity | PGP verification result, SHA-512/SHA-256 | Release pipeline |
| Functional | Smoke/readiness, endpoint chính, TLS, auth | Test report/monitor |
| Operational | Error rate, latency, restart, heap/GC, pool | APM/metrics/log |
| Audit | Advisory/CVE, change ticket, người thực hiện/phê duyệt, timestamp UTC | Change management |

Không cần lưu toàn bộ output của `VM.system_properties` hoặc môi trường process. Chỉ trích các trường cần thiết, che thông tin nhạy cảm và giữ nguyên nguồn, timestamp, node và PID để có thể truy xuất.

### 11.1. Ví dụ bản ghi xác minh

~~~text
service: orders-api
environment: production
node: app-node-03
runtime_instance: tomcat-orders
process_pid: 18422
process_started_at_utc: 2026-11-28T14:05:11Z
tomcat_version: Apache Tomcat/10.1.x
catalina_home: /opt/tomcat-10.1
catalina_base: /srv/tomcat/orders
java_vendor: <vendor from running JVM>
java_runtime_version: <runtime version from PID>
java_home: <runtime path>
application_release: orders-2026.11.28.3
war_sha256: <verified hash>
container_digest: N/A
security_advisory: <CVE or release reference>
change_id: CHG-2026-1128
direct_health: PASS
load_balancer_health: PASS
startup_log: PASS
rollback_artifact: <approved release id>
verified_at_utc: 2026-11-28T14:12:00Z
~~~

Các giá trị <...> phải được thay bằng dữ liệu thực; không để placeholder trong bằng chứng đóng change. Ví dụ không cung cấp phiên bản patch cụ thể vì nó phụ thuộc release thực tế của tổ chức. Mỗi node phải có bản ghi riêng hoặc một báo cáo có danh sách node và kết quả từng node.

## 12. Tiêu chí nghiệm thu lịch vá và bằng chứng

| Mã | Kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| P01 | Inventory | Có đủ node/instance và owner, không chỉ một bản ghi theo service. |
| P02 | Advisory | Có nguồn, CVE/release, phiên bản bị ảnh hưởng và bản có fix. |
| P03 | Prioritization | Có risk rationale, SLA, workaround và ngoại lệ nếu cần. |
| P04 | Artifact integrity | Checksum khớp và chữ ký được xác minh theo quy trình. |
| P05 | Runtime Tomcat | Phiên bản lấy từ đúng instance/process sau restart. |
| P06 | Runtime Java | Vendor/version/home được lấy từ đúng PID hoặc startup evidence. |
| P07 | Rollout | Từng node đã được cập nhật hoặc có ngoại lệ rõ ràng. |
| P08 | Functional | Smoke/readiness và regression quan trọng đạt. |
| P09 | Operations | Log, error rate, latency và resource ổn định trong thời gian theo dõi. |
| P10 | Audit | Có change ID, người thực hiện, phê duyệt, timestamp và bằng chứng truy xuất được. |

Một thay đổi chỉ được đóng khi biết rõ node nào chưa vá, node nào thất bại, và ai chịu trách nhiệm xử lý tiếp. “Deployment thành công” từ CI không thay thế việc xác minh runtime trên production.

## 13. Bài tập thực hành

### Bài tập A — Tìm node đang chạy bản cũ

Một service có ba Tomcat node sau một đợt rolling update. Pipeline báo thành công và image tag trên Deployment đã đổi. Hãy thiết kế cách thu thập:

1. Danh sách replica/pod và image digest thực tế.
2. PID JVM của từng container.
3. Tomcat version từ startup/runtime evidence.
4. Java vendor, runtime version và java.home từ PID.
5. Startup time và trạng thái readiness.
6. Request trực tiếp vào từng pod và request qua load balancer.

Giải thích vì sao chỉ xem Deployment manifest hoặc `java -version` trên máy quản trị chưa đủ để kết luận cả ba node đã được vá.

### Bài tập B — Xử lý advisory giữa hai cửa sổ định kỳ

Tomcat đang chạy một patch cũ. Apache công bố advisory mới; một điều kiện khai thác có vẻ phù hợp với connector đang bật. Hãy lập phiếu xử lý gồm: asset bị ảnh hưởng, CVE, release chứa fix, exposure, ưu tiên, workaround, test cần chạy, canary, rollback và SLA. Nếu chưa thể vá ngay, ghi rõ người chấp nhận rủi ro và hạn đánh giá lại.

### Bài tập C — Thu thập bằng chứng đóng change

Tạo báo cáo cho một node staging sau khi nâng Tomcat và Java. Bắt buộc có PID, startup time, Tomcat version, Java runtime/vendor, CATALINA_HOME/BASE, WAR checksum, image digest nếu có, kết quả smoke test và change ID. Đối chiếu với manifest phát hành; ghi mọi chênh lệch và giải thích.

**Tiêu chí hoàn thành:** người học thiết lập được lịch vá có ưu tiên và owner, theo dõi được advisory của đúng vendor, chứng minh được phiên bản Tomcat/Java đang chạy trên từng node, xác minh tính toàn vẹn artifact và đóng một change bằng bằng chứng có thể kiểm toán.

## 14. Tài liệu tham khảo chính thức

1. [Apache Tomcat Security](https://tomcat.apache.org/security.html) — danh sách lỗ hổng và phiên bản Tomcat đã sửa.
2. [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) — trang tải bản phát hành; thay bằng nhánh đang triển khai.
3. [Apache Software Foundation — Verifying Releases](https://www.apache.org/info/verification.html) — xác minh checksum và chữ ký PGP.
4. [Oracle — Transitioning Java to more frequent security updates](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates) — lịch CPU/CSPU của Oracle và kế hoạch cập nhật Java.
5. [Oracle Security Fixing Policies](https://www.oracle.com/corporate/security-practices/assurance/vulnerability/security-fixing/) — chính sách cập nhật bảo mật Oracle.
6. [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — thay đổi và yêu cầu khi nâng cấp Tomcat.

*Lịch phát hành, advisory và phiên bản mới nhất thay đổi theo thời gian. Hãy ghi ngày truy cập và đối chiếu tài liệu chính thức của đúng vendor trước mỗi quyết định vá lỗi.*

