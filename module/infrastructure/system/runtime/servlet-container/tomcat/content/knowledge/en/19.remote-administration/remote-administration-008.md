# Bảo vệ JMX từ xa bằng xác thực, mã hóa và giới hạn mạng

Apache Tomcat chạy trong một tiến trình Java, vì vậy người vận hành có thể quan sát nhiều trạng thái của Tomcat và JVM qua **Java Management Extensions (JMX)**: số kết nối HTTP, số request, thread pool, session, datasource, heap, garbage collection và những MBean do ứng dụng đăng ký. JMX hữu ích cho giám sát và xử lý sự cố từ xa, nhưng cũng mở ra **bề mặt quản trị nhạy cảm**. Một kết nối JMX có đủ quyền có thể đọc thuộc tính nội bộ, thay đổi cấu hình qua MBean được phép ghi, gọi operation hoặc tác động đến hoạt động của tiến trình.

Mục tiêu của bài này là bảo vệ **JMX từ xa** bằng ba lớp không thể thay thế cho nhau: **xác thực và phân quyền**, **mã hóa đường truyền**, và **giới hạn mạng**. Việc bật JMX chỉ để kết nối được từ JConsole rồi để cổng quản trị truy cập công khai là một sai lầm bảo mật nghiêm trọng.

Bài thuộc chương **Quản trị từ xa** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, đặt trong bối cảnh vận hành Tomcat production: có reverse proxy, nhiều instance, file cấu hình nằm dưới CATALINA_BASE, và hệ thống giám sát cần thu thập metrics mà không được mặc nhiên có quyền điều khiển toàn bộ server. Các cấu hình dưới đây là ví dụ minh họa, phải kiểm tra theo **JDK/JVM vendor, phiên bản Tomcat, nền tảng và topology mạng đang chạy**.

## 1. JMX là gì và vì sao nhạy cảm?

JMX định nghĩa mô hình quản trị dựa trên **MBean (Managed Bean)**. MBean có thể cung cấp thuộc tính đọc được, thuộc tính có thể ghi, operation và notification. Tomcat xuất bản các MBean cho những thành phần như Connector, ThreadPool, GlobalRequestProcessor, Context, Manager và DataSource; JVM cũng có MBean liên quan đến memory, garbage collection, threads và operating system.

Khả năng có thể gặp:

- Đọc số request, error, byte được xử lý và thời gian xử lý.
- Quan sát thread pool, heap, GC, class loading và session.
- Xem một số cấu hình và trạng thái của Tomcat.
- Gọi operation hoặc ghi thuộc tính nếu MBean cung cấp và principal có quyền.
- Đọc MBean do ứng dụng/framework tạo; những MBean này có thể mang thông tin nội bộ hoặc cho phép thao tác nghiệp vụ.

**Không phải mọi MBean đều chỉ đọc.** Đặc biệt, một tài khoản có quyền JMX readwrite có thể có khả năng tác động mạnh hơn việc xem dashboard. Ngay cả một tài khoản readonly cũng có thể đọc dữ liệu nhạy cảm nếu MBean công bố thuộc tính không phù hợp. Vì vậy JMX phải được coi là **management plane** riêng, không phải API công khai cho khách hàng.

### JMX local và JMX remote

JDK thường cung cấp cơ chế quản trị cục bộ cho công cụ chạy trên cùng máy/đúng quyền hệ điều hành. Cơ chế remote management agent là phần cần cấu hình riêng để công cụ từ máy khác kết nối qua mạng.

Đừng đánh đồng những khả năng sau:

| Cơ chế | Kết nối điển hình | Kiểm soát truy cập |
|---|---|---|
| JMX cục bộ qua attach/local transport | Công cụ quản trị trên cùng host | Quyền hệ điều hành và khả năng attach/JVM |
| JMX từ xa qua RMI của JDK | JConsole, VisualVM hoặc monitoring agent tới JMX/RMI port | JMX authentication, access file, TLS, firewall |
| Tomcat Manager JMX Proxy Servlet | HTTP(S) endpoint trong ứng dụng Manager, nếu được cài/bật | Tomcat Manager roles, HTTPS, mạng và policy của ứng dụng |
| Java Flight Recorder hoặc công cụ chẩn đoán khác | JDK tooling, file hoặc agent | Cơ chế và quyền riêng của công cụ |

Bài này chủ yếu nói về **remote JMX/RMI management agent của JVM**. Tomcat Manager JMX Proxy Servlet là một bề mặt quản trị **khác**, không tự an toàn chỉ vì đã bảo vệ cổng RMI.

## 2. Kiến trúc remote JMX dùng RMI

Remote JMX mặc định của JDK thường dùng **Java RMI**. Client không nhất thiết thực hiện toàn bộ giao tiếp chỉ qua cổng mà người vận hành tưởng là cổng JMX.

~~~mermaid
sequenceDiagram
    participant C as JConsole / Monitoring client
    participant FW as Firewall / Network ACL
    participant R as RMI Registry :9010
    participant S as JMX RMI Server :9011
    C->>FW: Kết nối host:9010
    FW->>R: Tra cứu tên jmxrmi
    R-->>C: Stub chứa endpoint RMI của server
    C->>FW: Kết nối endpoint trong stub
    FW->>S: Giao tiếp quản trị qua TLS/RMI
    S-->>C: MBean data / operation result
~~~

Trong ví dụ minh họa, registry dùng cổng 9010 và RMI connector dùng cổng 9011. Mặc định khi chỉ cấu hình cổng registry, endpoint RMI phía sau **có thể dùng cổng động**, gây lỗi kết nối sau khi bước tra cứu thành công và gây khó khăn cho firewall.

Các thuộc tính thường gặp của JDK management agent:

| Thuộc tính JVM | Mục đích |
|---|---|
| com.sun.management.jmxremote | Kích hoạt cơ chế quản trị của JDK theo ngữ cảnh cấu hình |
| com.sun.management.jmxremote.port | Cổng remote JMX/RMI registry |
| com.sun.management.jmxremote.rmi.port | Cố định cổng RMI connector server, tránh cổng ngẫu nhiên |
| java.rmi.server.hostname | Hostname/IP được quảng bá trong RMI stub cho client |
| com.sun.management.jmxremote.authenticate | Bật yêu cầu xác thực JMX |
| com.sun.management.jmxremote.password.file | File chứa thông tin xác thực theo mô hình password-file của JDK |
| com.sun.management.jmxremote.access.file | File chỉ định quyền đọc/ghi của role |
| com.sun.management.jmxremote.ssl | Bật TLS cho kết nối JMX remote theo hỗ trợ của JDK |
| com.sun.management.jmxremote.ssl.need.client.auth | Yêu cầu chứng chỉ client khi dùng cơ chế TLS hỗ trợ mTLS |
| com.sun.management.jmxremote.registry.ssl | Bảo vệ cả RMI registry bằng TLS khi được JDK/client hỗ trợ |

Đây là các thuộc tính của **JVM management agent**, không phải thuộc tính Connector HTTP/AJP trong server.xml của Tomcat. Giá trị, mặc định và phạm vi chính xác cần đối chiếu tài liệu JDK đang chạy.

### Cổng cố định và RMI stub

Hai lỗi vận hành phổ biến:

1. Firewall chỉ cho phép 9010 nên client tìm thấy registry nhưng không kết nối được tới RMI server ở cổng khác.
2. Registry trả stub mang hostname/IP mà client không route hoặc resolve được, ví dụ hostname nội bộ của container, IP sau NAT hoặc localhost của máy server.

Giải pháp là cố định RMI port, chọn địa chỉ quảng bá đúng theo đường client sẽ kết nối và kiểm thử thực tế qua mạng/tunnel. **Không mở mọi cổng firewall** chỉ vì JMX bị lỗi.

Khi có NAT, Kubernetes, SSH tunnel hoặc load balancer, cần đảm bảo địa chỉ được quảng bá trong stub vẫn hợp lệ với client. Một kết nối TCP tới 9010 thành công **chưa chứng minh remote JMX đã hoạt động**.

## 3. Mô hình rủi ro của JMX remote

| Rủi ro | Nguyên nhân | Tác hại |
|---|---|---|
| Cổng JMX lộ Internet | Bind mọi interface, security group mở rộng | Quét cổng, dò thông tin dịch vụ và thử xác thực |
| Tắt authentication | authenticate=false | Client tới được endpoint có thể truy cập nhiều MBean mà không chứng minh danh tính |
| Không mã hóa | ssl=false trên đường mạng không đáng tin | Credential và dữ liệu quản trị có nguy cơ bị nghe lén/chỉnh sửa |
| Password yếu hoặc lộ file | File password có ACL sai, secret bị commit | Chiếm tài khoản giám sát/quản trị |
| Quyền readwrite cấp quá rộng | Một tài khoản monitoring có quyền thay đổi MBean | Thay đổi vận hành ngoài ý muốn hoặc bị lạm dụng |
| Registry/RMI port cấu hình thiếu | RMI port động, stub sai host | Phải mở firewall bừa bãi hoặc kết nối không ổn định |
| Certificate không kiểm tra | Client bỏ trust/hostname checks | Nguy cơ kết nối tới endpoint giả mạo |
| JMX trên nhiều Tomcat instance trùng port | Nhiều JVM cùng host dùng cùng port | Startup lỗi hoặc giám sát nhầm JVM |
| MBean tiết lộ dữ liệu | Application đăng ký MBean nhạy cảm | Rò rỉ secret/config dù tài khoản readonly |
| JMX Proxy HTTP không được kiểm soát | Manager có role mạnh, mở public | Tấn công management plane qua đường HTTP |

**Ba lớp phòng vệ độc lập**:

- *Authentication/authorization:* ai được phép đọc hay thao tác MBean?
- *Encryption/identity:* dữ liệu có được bảo mật trên đường truyền và client có xác minh đúng server?
- *Network isolation:* từ những host/tài khoản/mạng nào có thể mở connection đến endpoint?

Một lớp bị thiếu làm rủi ro tăng lên đáng kể. Firewall không thay mật khẩu; TLS không chứng minh người dùng được phép ghi MBean; authentication không ngăn nghe lén nếu truyền không mã hóa.

## 4. Nguyên tắc lựa chọn cách truy cập an toàn

Trước khi bật JMX remote, hãy xác nhận hệ thống thật sự cần **truy cập MBean từ bên ngoài JVM** hay chỉ cần metrics. Với nhu cầu monitoring thông thường, một exporter/agent đã được kiểm soát chạy cục bộ và đẩy metrics qua kênh bảo mật có thể giảm số lượng client cần quyền JMX trực tiếp.

Các lựa chọn triển khai:

1. **Ưu tiên mạng quản trị riêng:** JMX chỉ cho phép từ collector/bastion được phê duyệt, không public.
2. **Bật JMX authentication và hạn chế role:** tài khoản monitor chỉ có quyền readonly; thao tác readwrite tách riêng và có quy trình phê duyệt.
3. **Bật TLS cho luồng JMX/RMI:** cung cấp certificate, keystore/truststore và xác minh hostname/chain; nếu registry chưa mã hóa cần đánh giá rủi ro và kiểm soát đường registry.
4. **Cố định cả các cổng cần thiết:** cấu hình registry port và RMI server port để firewall có chính sách tối thiểu.
5. **Áp dụng firewall/ACL hai chiều:** chỉ nguồn quản trị được phép, theo từng destination/port và môi trường.
6. **Đối với truy cập ad hoc:** ưu tiên VPN, bastion hoặc SSH tunnel phù hợp, nhưng vẫn cần hiểu các endpoint RMI trong stub.
7. **Giám sát và audit:** ai kết nối, từ đâu, có thất bại xác thực hay invocation bất thường không; hạn chế log secret.

Không đưa JMX vào Kubernetes Ingress HTTP hoặc reverse proxy HTTP thông thường chỉ vì nó dùng port TCP: JMX/RMI **không phải HTTP** và có cơ chế registry/stub riêng.

## 5. Bật JMX remote trong tiến trình Tomcat: cấu hình minh họa

Đối với Tomcat chạy bằng catalina.sh trên Linux, JVM options thường được đặt trong **CATALINA_OPTS** thông qua setenv.sh của đúng CATALINA_BASE. Không nhét mọi tùy chọn vào JAVA_OPTS một cách tùy tiện: JAVA_OPTS có thể áp dụng cho cả các lệnh stop hoặc công cụ phụ, dẫn đến mở port management ngoài ý định hoặc xung đột cổng giữa các JVM. Với Tomcat chạy dưới systemd, Windows Service hoặc container, điểm cấu hình tùy thuộc service wrapper hoặc entrypoint thực tế.

Ví dụ một instance được phép lắng nghe trên **mạng quản trị nội bộ**; địa chỉ, cổng và đường dẫn chỉ là placeholder:

~~~bash
# CATALINA_BASE/bin/setenv.sh, dùng cho tiến trình Tomcat này
# Yêu cầu chuẩn bị trước keystore TLS và file xác thực hợp lệ.
CATALINA_OPTS="$CATALINA_OPTS \
  -Dcom.sun.management.jmxremote \
  -Dcom.sun.management.jmxremote.port=9010 \
  -Dcom.sun.management.jmxremote.rmi.port=9011 \
  -Dcom.sun.management.jmxremote.authenticate=true \
  -Dcom.sun.management.jmxremote.password.file=/etc/tomcat/jmx/jmxremote.password \
  -Dcom.sun.management.jmxremote.access.file=/etc/tomcat/jmx/jmxremote.access \
  -Dcom.sun.management.jmxremote.ssl=true \
  -Djavax.net.ssl.keyStore=/etc/tomcat/jmx/server.p12 \
  -Djavax.net.ssl.keyStoreType=PKCS12 \
  -Djava.rmi.server.hostname=jmx-tomcat-01.mgmt.example"
export CATALINA_OPTS
~~~

**Đây chưa phải cấu hình chạy được độc lập.** Người vận hành còn phải tạo server certificate và private key hợp lệ trong keystore, cung cấp **keystore password** bằng phương thức quản lý secret được JDK/vendor và cơ chế khởi động hỗ trợ, chuẩn bị file account/ACL và áp dụng firewall. Không đưa mật khẩu keystore trực tiếp vào ví dụ, command line, ticket, Git hoặc file có quyền đọc rộng. Nếu keystore không tải được hoặc chứng chỉ không hợp lệ, JMX có thể không khởi tạo được hoặc client không thể bắt tay TLS.

Để **giới hạn bind address** tại JVM, một số phiên bản JDK hỗ trợ thuộc tính com.sun.management.jmxremote.host; cần kiểm tra nó áp dụng lên endpoint nào và có được vendor hỗ trợ hay không. **java.rmi.server.hostname chỉ quyết định địa chỉ quảng bá trong RMI stub, không phải firewall hoặc cam kết socket chỉ bind vào interface đó.** Vì vậy vẫn phải có network policy/firewall và xác minh bằng công cụ quan sát socket trên host.

### Tránh sai instance và port

Khi một máy chủ có nhiều Tomcat instance:

- Mỗi JVM phải có cặp registry/RMI port riêng nếu cùng sử dụng một network namespace.
- Cấu hình đúng CATALINA_BASE của instance, không nhầm với CATALINA_HOME dùng chung.
- Các MBean thuộc instance nào phải được gắn vào dashboard đúng instance đó.
- Cần xem exit/startup log nếu tiến trình không khởi động do port trùng hoặc file credential sai permission.

JMX được kích hoạt từ lúc JVM khởi động theo cơ chế management agent; chỉnh file setenv.sh rồi reload web application **không tự bảo đảm** rằng agent đã nhận các tùy chọn mới. Với thay đổi thuộc tính JVM, thường phải restart instance theo quy trình vận hành an toàn và xác minh lại socket/TLS.

## 6. Xác thực: password file và access file

JDK management agent có thể dùng cơ chế **file-based authentication** với hai file riêng:

1. Password file ánh xạ tên role sang password, ví dụ monitorRole và controlRole.
2. Access file cho biết mỗi role có quyền readonly hay readwrite.

Nội dung **minh họa, không được sử dụng mật khẩu trong ví dụ**:

~~~text
# /etc/tomcat/jmx/jmxremote.password
monitorRole <secret-generated-in-secret-manager>
controlRole <different-strong-secret>
~~~

~~~text
# /etc/tomcat/jmx/jmxremote.access
monitorRole readonly
controlRole readwrite
~~~

Phải thay placeholder bằng giá trị bí mật được cấp qua quy trình an toàn. Không bao giờ commit file password vào Git, gửi qua chat/ticket, đóng gói trong WAR hoặc sao chép công khai từ hệ thống production.

Quy tắc phân quyền:

- Tài khoản giám sát thông thường chỉ cần **readonly**.
- Tài khoản readwrite chỉ cấp cho người hoặc công cụ cần thực sự gọi operation thay đổi trạng thái.
- Dùng account khác nhau cho các hệ thống giám sát nếu cần truy vết và rotation độc lập.
- Không chia sẻ credential của JMX với tài khoản đăng nhập ứng dụng hoặc Tomcat Manager.
- Audit các MBean nhạy cảm; readonly không bảo đảm mọi attribute đều không chứa secret.

### Quyền filesystem là một phần của xác thực

Với JDK management agent, password file có quy tắc permission chặt chẽ: trên nhiều JDK/Unix, agent có thể từ chối khởi động nếu file có thể được đọc bởi group/others. Người dùng chạy JVM cần đọc được file, còn các user không liên quan thì không.

Ví dụ trên máy Linux nơi Tomcat chạy bằng OS account tomcat:

~~~bash
# Thực hiện bởi người quản trị được ủy quyền, sau khi file đã được tạo an toàn.
chown tomcat:tomcat /etc/tomcat/jmx/jmxremote.password
chmod 600 /etc/tomcat/jmx/jmxremote.password

chown tomcat:tomcat /etc/tomcat/jmx/jmxremote.access
chmod 600 /etc/tomcat/jmx/jmxremote.access

chmod 700 /etc/tomcat/jmx
~~~

Đường dẫn, owner và group thay theo hệ thống thật. Nếu thư mục còn chứa keystore, cần bảo đảm account Tomcat đọc được server key nhưng account khác không đọc được. Trên Windows dùng NTFS ACL và chính sách của JDK/vendor thay vì chmod.

Một câu hỏi kiểm toán cần trả lời: **ai có thể đọc file chứa mật khẩu JMX và server TLS private key?** Nếu nhiều user có shell trên host, việc mở port chỉ cho mạng quản trị vẫn không đủ để bảo vệ các secret bị lộ từ filesystem.

### Nếu dùng xác thực ngoài file

JMX connector có cơ chế mở rộng bằng authenticator, JAAS hoặc tích hợp của công cụ quản trị tùy JVM/agent. Khi dùng provider ngoài, phải xác định cách mapping principal đến quyền MBean, chính sách rotation, khóa account và audit. Đừng chỉ thêm tên JAAS vào cấu hình rồi giả định vẫn dùng nguyên file-based access semantics nếu cơ chế xác thực đã thay đổi.

## 7. Mã hóa: TLS, truststore và chứng chỉ

Mục tiêu của TLS là bảo vệ **tính bí mật và toàn vẹn** của giao tiếp quản trị qua mạng, đồng thời cho phép client xác minh đang kết nối tới đúng server. Bật SSL/TLS ở một reverse proxy HTTP thông thường **không tự mã hóa được remote JMX/RMI** vì đây là giao thức khác.

Trong JDK management agent, com.sun.management.jmxremote.ssl=true yêu cầu TLS cho kết nối JMX remote mà agent cấu hình. Để vận hành đúng phải chuẩn bị:

- **Server keystore** có private key và certificate của endpoint quản trị.
- **Certificate SAN/hostname** khớp với endpoint mà client dùng kết nối và có chain tin cậy.
- **Client truststore** hoặc nguồn CA được client tin tưởng.
- **Keystore password/secret** được quản lý qua công cụ cấp phát an toàn của môi trường.
- **Giao thức và cipher suites** không dùng phiên bản yếu theo chính sách JDK và tổ chức.
- **Kiểm tra hết hạn và rotation** trước khi chứng chỉ hết hiệu lực.

Khi muốn áp dụng **mutual TLS (mTLS)**, cần cấu hình agent yêu cầu chứng chỉ client, đồng thời thiết lập truststore ở server để xác minh CA/client certificate. Ví dụ thuộc tính thường được dùng:

~~~text
com.sun.management.jmxremote.ssl=true
com.sun.management.jmxremote.ssl.need.client.auth=true
~~~

Yêu cầu chứng chỉ client **không mặc nhiên thay thế** username/password authentication và JMX access file. Hãy xác định rõ mô hình danh tính: mTLS cấp lớp xác minh client ở transport, còn quyền đọc/ghi MBean do JMX authorization quyết định theo cấu hình agent. Không vô hiệu hóa authenticate=true chỉ vì đã có mTLS mà chưa có mô hình quyền thay thế được thẩm định.

### RMI registry có được mã hóa không?

Đây là chi tiết dễ bị bỏ quên: JMX RMI có **registry lookup** và **kết nối tới RMI server**. Một cấu hình có TLS trên kết nối JMX connector không nhất thiết có TLS cho bước lookup registry nếu không cấu hình riêng.

Một số JDK hỗ trợ:

~~~text
com.sun.management.jmxremote.registry.ssl=true
~~~

Tùy chọn này yêu cầu client hỗ trợ kết nối tới RMI registry sử dụng TLS; các công cụ JConsole/VisualVM và phiên bản JDK có thể cần cấu hình riêng hoặc client socket factory tương thích. **Không bật một thuộc tính rồi suy ra toàn bộ đường kết nối đã mã hóa mà chưa thử thực tế.** Nếu môi trường chưa hỗ trợ TLS registry, giới hạn registry port ở mạng private và/hoặc đặt cả tuyến trong VPN/SSH tunnel đã được mã hóa, đồng thời đánh giá rủi ro theo chính sách bảo mật.

### Không bỏ kiểm tra chứng chỉ để chữa lỗi kết nối

Các lỗi như certificate_unknown, PKIX path building failed, hostname mismatch hoặc handshake failure thường liên quan CA, SAN, truststore hoặc policy TLS. Cần sửa trust chain, tên host hoặc certificate đã cấp, không dùng cơ chế chấp nhận mọi certificate như một giải pháp lâu dài.

Nếu monitoring agent tự cấu hình truststore, kiểm tra kỹ **truststore của tiến trình client** và **keystore của Tomcat JVM**: hai phía có vai trò khác nhau. Trong mTLS, cả hai bên có thể vừa cần key material của mình vừa phải tin CA của bên còn lại.

## 8. Giới hạn mạng: chỉ mở cho hệ thống quản trị được phép

Ngay cả khi xác thực và TLS đã hoạt động, cổng JMX/RMI vẫn nên ở **mạng riêng**, không có địa chỉ public hoặc đường ingress tự do từ Internet. Kẻ tấn công không cần đăng nhập để quét phiên bản dịch vụ, gây quá tải kết nối hoặc thử khai thác các lỗi triển khai.

Mô hình đề xuất:

~~~text
Internet / Client công khai
        |
        v
CDN / Reverse Proxy -- HTTPS --> Tomcat HTTP Connector :8080
        |
        X  Không được route tới cổng JMX

Monitoring/VPN/Bastion (10.20.0.50)
        |
        |  TCP 9010 (registry), 9011 (RMI server)
        |  + TLS, JMX authentication
        v
Tomcat JVM trên mạng quản trị (10.20.0.11)
~~~

Ví dụ chính sách firewall:

| Nguồn | Đích | Port/protocol | Chính sách |
|---|---|---|---|
| Monitoring collector 10.20.0.50/32 | Tomcat management IP | TCP 9010 | ALLOW |
| Monitoring collector 10.20.0.50/32 | Tomcat management IP | TCP 9011 | ALLOW |
| Bastion hoặc VPN subnet được phê duyệt | Tomcat management IP | TCP 9010, 9011 | ALLOW theo nhu cầu |
| Mạng ứng dụng khác | Tomcat management IP | TCP 9010, 9011 | DENY |
| Internet / public subnets | Tomcat management IP | TCP 9010, 9011 | DENY |

Địa chỉ trong bảng chỉ là ví dụ mạng nội bộ. Khi thiết kế thực tế:

- Áp dụng **default deny** cho các port JMX cả IPv4 lẫn IPv6 nếu cả hai stack được bật.
- Xác nhận rule tại host firewall, security group/cloud firewall, network policy container và tuyến VPN/bastion.
- Không tin hoàn toàn bind address; network policy là lớp bảo vệ độc lập.
- Mỗi Tomcat instance chỉ chấp nhận đúng các source quản trị cần thiết.
- Nếu monitoring collector có IP động, dùng nhóm mạng/định danh được quản lý thay vì mở cả subnet rất rộng.
- Giới hạn SSH/bastion ở user được phép, MFA, audit và thời gian session phù hợp.

Nếu một service khác trên cùng host có thể kết nối tới localhost, **bind loopback không có nghĩa cách ly giữa các process cùng máy**. Quyền hệ điều hành và trust giữa những workload cùng network namespace vẫn quan trọng.

### Quy tắc riêng khi triển khai container/Kubernetes

Trong Kubernetes, Service hoặc Pod IP và advertised RMI hostname có thể thay đổi sau reschedule. Một JMX endpoint đặt trong Pod:

1. Không nên được expose ra public LoadBalancer/Ingress mặc định.
2. Nên được monitor bằng agent sidecar/local exporter được kiểm soát hoặc đường quản trị riêng.
3. Cần network policy để chỉ collector/bastion truy cập.
4. Phải xử lý mapping RMI stub tới địa chỉ/port có thể kết nối trong topology thực tế.
5. Phải phân biệt **port của JVM**, containerPort, Service port và địa chỉ mà client nhận từ RMI registry.

Kubernetes Ingress HTTP thường không hiểu Java RMI; nếu cần L4 proxy, vẫn phải đảm bảo cặp endpoint và địa chỉ trong stub được xử lý chính xác. Nhiều hệ thống chọn local exporter để tránh việc quản lý remote JMX trực tiếp xuyên qua NAT/overlay network.

## 9. Truy cập qua VPN hoặc SSH tunnel

Đối với kiểm tra ad hoc từ laptop của người vận hành, không nên mở JMX ra Internet chỉ để dùng JConsole. Một giải pháp là đi qua **VPN/bastion** hoặc SSH tunnel, đồng thời vẫn áp dụng authentication và TLS end-to-end nếu chính sách yêu cầu.

### Vì sao tunnel JMX khó hơn tunnel HTTP?

Với HTTP, chuyển tiếp một port thường đủ. Với JMX/RMI, client kết nối tới registry rồi nhận stub trỏ tới RMI server. Nếu stub quảng bá 10.20.0.11:9011 nhưng laptop chỉ tunnel 127.0.0.1:9010, client có thể cố kết nối thẳng đến 10.20.0.11:9011 và thất bại.

Trong một **mô hình chỉ local-access trên chính host Tomcat**, có thể cấu hình (khi JDK hỗ trợ):

~~~text
com.sun.management.jmxremote.port=9010
com.sun.management.jmxremote.rmi.port=9011
com.sun.management.jmxremote.host=127.0.0.1
java.rmi.server.hostname=127.0.0.1
~~~

Khi cả registry và RMI server thực sự chỉ bind vào loopback và RMI stub cũng quảng bá loopback, từ laptop có thể chuyển tiếp cả hai port:

~~~bash
ssh -N \
  -L 9010:127.0.0.1:9010 \
  -L 9011:127.0.0.1:9011 \
  ops@tomcat-management-host
~~~

Sau đó công cụ JMX ở laptop thử kết nối tới **localhost:9010**. Ví dụ JMX service URL:

~~~text
service:jmx:rmi:///jndi/rmi://127.0.0.1:9010/jmxrmi
~~~

Đây là mô hình tối giản: SSH server nằm trên đúng host chạy Tomcat, local port chưa bị chiếm và mạng/ACL cho phép thiết lập tunnel. Nếu SSH chỉ kết nối đến một bastion khác, phần destination của -L, advertised address và tuyến từ bastion tới Tomcat phải được thiết kế lại.

**Quan trọng:** phải xác nhận com.sun.management.jmxremote.host được hỗ trợ và thực sự ràng buộc endpoint trong JDK đang sử dụng; không chỉ đặt java.rmi.server.hostname rồi cho rằng port không lắng nghe trên interface khác. Kiểm tra socket thực tế và firewall. Nếu các client trong mạng quản trị phải truy cập trực tiếp, cấu hình advertised address phù hợp với mạng đó thay vì 127.0.0.1.

### SSH tunnel có thay TLS không?

SSH mã hóa đoạn đường đi **bên trong tunnel**. Nhưng nếu một đầu tunnel kết nối tới host khác qua mạng không được tin cậy, có thể còn đoạn không mã hóa. TLS end-to-end trên JMX cho phép kiểm tra danh tính server độc lập với tunnel. Vì vậy lựa chọn an toàn ưu tiên là **TLS + JMX authentication + network restriction**, còn VPN/SSH bổ sung một đường truy cập được kiểm soát.

Trong test lab cô lập, đôi khi người vận hành dùng SSL disabled bên trong một SSH tunnel đã được bảo vệ; không nên biến ngoại lệ đó thành mặc định production hoặc dùng khi có đường truy cập trực tiếp chưa được chặn.

## 10. Kiểm chứng cấu hình từ phía server

Sau khi thay đổi JVM options, cần xác nhận **giá trị thực của tiến trình đang chạy** thay vì chỉ đọc file setenv.sh hoặc manifest. Phương pháp:

1. Xác định PID của đúng Tomcat instance và CATALINA_BASE.
2. Kiểm tra startup log có lỗi password file, permission, keystore/TLS hoặc port binding không.
3. Xem các port JMX/RMI thực sự đang LISTEN trên IP nào.
4. Đối chiếu process command line/JVM properties với cấu hình dự kiến, nhưng giữ kín mọi secret trong output.
5. Test từ host được allow và host bị deny.
6. Thử xác thực và phân quyền MBean bằng hai role riêng.
7. Xác minh TLS/certificate từ JMX client tin cậy.

Trên Linux, các lệnh chỉ đọc tham khảo:

~~~bash
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'
ss -lntp
~~~

Nếu có quyền với JVM:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

Thay phần <pid> bằng PID thật; hai lệnh jcmd có thể để lộ **system properties nhạy cảm** nếu môi trường lỡ truyền secret qua command line. Chỉ chạy ở kênh quản trị có quyền, không dán output thô lên ticket hoặc chat. Khi thống kê kết quả, chỉ báo thuộc tính cần thiết như cổng, SSL/auth on/off và bind address, không hiện keystore password.

### Phân biệt LISTEN với quyền truy cập thực

Nhìn thấy TCP 9010/9011 ở trạng thái LISTEN **chỉ chứng minh JVM/tiến trình đang lắng nghe**. Điều đó chưa đủ để xác định:

- Firewall có chặn Internet hay không.
- TLS handshake có thành công và certificate có được client tin hay không.
- Tài khoản JMX có xác thực hợp lệ hay không.
- Client có đi tiếp từ RMI registry tới JMX RMI server được không.
- User readonly có thực sự bị chặn trước những write operations hay không.

Một kiểm thử nghiệm thu phải đi **từ client thực tế**, qua đúng network path và hoàn tất authentication, read, authorization-negative test; không dừng ở kết quả port scan thành công.

## 11. Kiểm chứng bằng JConsole hoặc monitoring client

Với JConsole do JDK cung cấp, người quản trị có thể kết nối qua địa chỉ RMI service URL hoặc theo dạng host:port tùy công cụ. Khi cần thử service URL, dùng:

~~~text
service:jmx:rmi:///jndi/rmi://jmx-tomcat-01.mgmt.example:9010/jmxrmi
~~~

Trong môi trường dùng SSH tunnel với advertised address 127.0.0.1, service URL tương ứng sẽ dùng 127.0.0.1:9010. Cung cấp username/password qua giao diện hoặc một secret provider được kiểm soát; **không đặt mật khẩu trong URL, shell history hoặc command-line argument**.

Đối với TLS:

- Công cụ client phải có truststore chứa CA cấp certificate của JMX server.
- Hostname dùng kết nối và hostname được server quảng bá phải phù hợp với đường đi mạng và cách xác minh danh tính.
- Nếu server yêu cầu mTLS, client phải có certificate/private key phù hợp và server phải tin CA của client.
- Nếu RMI registry cũng yêu cầu TLS, công cụ phải hỗ trợ SSL registry hoặc cấu hình socket factory tương thích.

Một số phiên bản JConsole/VisualVM/plugin không có trải nghiệm cấu hình giống nhau. Chẳng hạn, client có thể kết nối khi registry không dùng TLS nhưng không tra cứu registry SSL nếu không được cấu hình bổ sung. Đó là lỗi tương thích client, **không phải lý do cho phép JMX không xác thực hoặc mở port công khai**.

### Bài kiểm thử có và không có quyền

| Kịch bản | Kết quả mong đợi |
|---|---|
| Client từ máy monitoring được allow, certificate hợp lệ và role readonly đúng | Kết nối và đọc những MBean được phép |
| Password sai | Authentication thất bại; không xem được MBean |
| Role readonly cố ghi attribute/gọi operation yêu cầu quyền write | Bị từ chối theo policy của JMX agent |
| Role readwrite được phê duyệt thực hiện operation không phá hoại trong môi trường test | Chỉ thành công theo policy và quyền MBean thực tế |
| Client không tin CA hoặc certificate sai tên/đã hết hạn | TLS/identity verification thất bại |
| Client không có certificate khi server bắt buộc mTLS | Không hoàn tất mutual TLS handshake |
| Client ở mạng không nằm trong allowlist | Không kết nối được đến management ports |
| Registry port tới được nhưng RMI port bị chặn | Lookup có thể thành công, kết nối MBean thất bại |
| Client tới đúng port nhưng stub quảng bá địa chỉ không route được | Kết nối registry được, bước RMI tiếp theo thất bại |

**Không thực hiện write operation nguy hiểm trên Tomcat production chỉ để thử readwrite.** Trong môi trường test, chọn một MBean không gây tác động hoặc dùng một MBean thử nghiệm được phép. Với production, có thể kiểm tra policy file, test negative readonly và audit trong môi trường staging tương đương.

### Không dùng curl để thử JMX/RMI

JMX/RMI không phải HTTP, nên lệnh curl đến cổng 9010 không chứng minh protocol hoạt động. Công cụ kiểm tra TCP chỉ cho biết socket reachable; cần một **JMX client thật** để thực hiện registry lookup, TLS handshake, authentication và thao tác MBean.

## 12. Tách vai trò monitoring và vận hành thay đổi

Một hệ thống thu thập metrics định kỳ hiếm khi cần quyền write. Nếu cấp role readwrite cho toàn bộ collector, một lỗi cấu hình hoặc compromise của collector có thể tác động lên nhiều JVM.

Mô hình quyền tham khảo:

| Đối tượng | Quyền JMX | Đường mạng | Kiểm soát bổ sung |
|---|---|---|---|
| Monitoring collector | readonly | Chỉ IP/namespace collector đến cổng JMX | Credential riêng, rotation, dashboard hạn chế |
| SRE điều tra sự cố | readonly theo phiên/bastion | VPN hoặc SSH tunnel có audit | MFA, thời gian truy cập giới hạn |
| Nhóm thay đổi cấu hình | readwrite khi thực sự cần | Mạng quản trị phân quyền | Phê duyệt, ghi nhận thao tác, rollback |
| Ứng dụng web công khai | Không cần quyền JMX | Không route tới JMX | Tách management plane |
| Đối tác ngoài | Không cấp theo mặc định | Không mở JMX | Cân nhắc xuất metrics đã lọc thay thế |

Những MBean được đọc cũng cần được review. Một MBean của ứng dụng có thể vô tình công bố JDBC URL chứa credential, environment variables hoặc thông tin tenant. File access của JDK thường phân quyền **theo role read/write tổng quát** chứ không phải thay thế mọi chính sách phân quyền mức thuộc tính ứng dụng. Nếu cần giới hạn chi tiết MBean/attribute, hãy chọn connector, exporter hoặc proxy quản trị có khả năng lọc dữ liệu phù hợp, và kiểm toán schema MBean.

### Dùng exporter cục bộ khi chỉ cần số liệu

Với yêu cầu Prometheus/Grafana, một JMX exporter chạy như Java agent hoặc process cục bộ có thể thu thập MBean rồi công bố tập metrics đã lọc. Cách này có thể giúp giảm nhu cầu mở cổng remote JMX rộng cho mọi dashboard.

Tuy nhiên exporter HTTP **tự nó cũng là endpoint** cần bảo vệ nếu mang thông tin nội bộ: phải giới hạn bind/source, TLS/auth ở lớp thích hợp và chỉ export các metric cần thiết. Không đưa mọi attribute JMX thành metric công khai.

## 13. Tomcat Manager JMX Proxy và JmxRemoteLifecycleListener

Một số tài liệu Tomcat mô tả **JMX Proxy Servlet** ở ứng dụng Manager và tùy chọn **JMX Remote Lifecycle Listener** trong bộ extras hoặc cơ chế khác theo từng phiên bản.

### JMX Proxy Servlet của Tomcat Manager

Manager application có thể cung cấp HTTP interface để tra cứu MBean, đọc attribute hoặc gọi operation thông qua JMX Proxy Servlet, với role Tomcat Manager phù hợp (thường là manager-jmx). Đây **không phải cùng endpoint** với JDK RMI registry/JMX connector.

Hệ quả vận hành:

- Tắt hoặc firewall cổng JMX/RMI **không tự khóa đường HTTP Manager** nếu Manager vẫn được cài và mở.
- Bảo vệ Manager bằng HTTPS, authentication/role đúng mức, giới hạn mạng và audit riêng.
- Không cấp quyền manager-jmx rộng rãi chỉ để một hệ thống giám sát lấy vài chỉ số.
- Đừng đưa các URL manager/jmxproxy ra Internet hoặc sử dụng password trong URL/query string.

Nếu không cần Manager/JMX Proxy Servlet trong production, hãy vô hiệu hóa hoặc loại bỏ bề mặt quản trị không sử dụng theo quy trình triển khai Tomcat.

### JmxRemoteLifecycleListener

Một số cấu hình Tomcat sử dụng listener hỗ trợ remote JMX với cơ chế cổng/bind riêng. Khả năng có mặt, package/class, thuộc tính và cách cài đặt phụ thuộc bản Tomcat/extras. Không chép cấu hình listener từ bản Tomcat cũ rồi cho rằng nó đang được cài trong mọi instance.

Nếu dùng listener hoặc một JMX connector tùy biến:

1. Xác định listener/agent nào thực sự mở cổng.
2. Kiểm tra nó có áp dụng authentication và SSL giống các thuộc tính của JDK management agent hay không.
3. Xác nhận cổng thực, advertised endpoint, RMI registry và firewall.
4. Không bật đồng thời nhiều remote JMX connector ngoài ý muốn.
5. Kiểm thử positive/negative auth và TLS trên connector **đang chạy**.

**Bảo mật JMX phải được đánh giá cho từng endpoint quản trị thực tế**, không chỉ theo tên một thuộc tính trong tài liệu.

## 14. Chẩn đoán lỗi kết nối theo tầng

| Triệu chứng | Giả thuyết chính | Kiểm tra ưu tiên |
|---|---|---|
| JConsole không thấy cổng 9010 mở | Agent chưa bật, sai JVM/CATALINA_BASE, port conflict | Startup log, JVM properties, ss/netstat |
| Kết nối tới 9010 được nhưng timeout sau registry lookup | RMI server port động hoặc 9011 bị firewall chặn | com.sun.management.jmxremote.rmi.port, ACL hai port |
| Client cố tới IP/host không thể truy cập | RMI stub quảng bá sai địa chỉ | java.rmi.server.hostname, DNS/NAT/tunnel |
| Username/password đúng trong file nhưng bị reject | Sai file đang load, lỗi encoding/permission, credential chưa áp dụng | Đường dẫn file, service user, startup log, rotation |
| Readonly đọc được nhưng không invoke được write | Quyền được giới hạn đúng hoặc operation đòi write | Access file, phân loại operation; đừng tăng quyền vô cớ |
| SSL handshake failure | Certificate/CA/truststore/cipher/TLS version không khớp | JDK TLS logs có kiểm soát, certificate validity và SAN |
| Client không tra cứu được registry sau khi bật registry SSL | Client không hỗ trợ secure registry hoặc socket factory sai | Client JDK/plugin và cấu hình SSL registry |
| Lúc được lúc không trên nhiều node | Firewall/config/port/credential khác nhau, sai node | Đối chiếu inventory và từng instance |
| Bật JMX làm Tomcat không khởi động | Password file permission, port trùng, TLS keystore lỗi | Startup exception và JVM stderr |
| Monitoring thấy một instance khác | Sai cổng, NAT/Service routing, label dashboard | PID, instance ID, CATALINA_BASE, MBeans |
| Metrics vẫn hiển thị sau khi đóng JMX | Metrics cache hoặc exporter lấy nguồn khác | Timestamps và pipeline scrape thực tế |

### Phân biệt từng loại lỗi

**Connection refused** thường gợi ý không có process listen trên địa chỉ/cổng, nhưng cũng có thể do firewall phản hồi reject. **Timeout** thường gợi ý packet bị drop, route không đến đích hoặc một bước RMI không phản hồi. **Authentication failed** chứng tỏ đã đi sâu hơn vào protocol, nhưng cần xem TLS/client certificate có vượt qua hay chưa. **Access denied** sau login có thể là quyền readonly đang hoạt động đúng.

Đừng sửa đồng thời firewall, SSL, credential và hostname rồi không biết thay đổi nào giải quyết vấn đề. Thử từng lớp từ socket → registry → RMI server → TLS → authentication → authorization → MBean operation.

## 15. Tình huống thực tế 1: registry port mở nhưng JConsole vẫn timeout

**Bối cảnh:** SRE mở VPN và có thể kết nối TCP tới port 9010 của máy Tomcat. JConsole vẫn báo không thể kết nối. Bộ phận mạng đề nghị mở toàn bộ TCP port đến host.

**Quan sát:**

- Port 9010 đang LISTEN và registry lookup có phản hồi.
- Firewall chỉ cho phép port 9010.
- JVM chưa cấu hình cố định com.sun.management.jmxremote.rmi.port.
- RMI stub trỏ tới cổng ngẫu nhiên được JVM sử dụng.

**Nguyên nhân:** Remote JMX/RMI có ít nhất hai bước. Registry trả một endpoint khác mà client không tới được; port scan registry không chứng minh quyền kết nối vào RMI server.

**Cách khắc phục:**

1. Chọn RMI server port cố định, ví dụ 9011, phù hợp với JDK/protocol handler.
2. Chỉ mở TCP 9010 và 9011 từ subnet/collector được phép, không mở tất cả TCP port.
3. Kiểm tra java.rmi.server.hostname để endpoint quảng bá là tên/IP client route được.
4. Khởi động lại đúng Tomcat instance theo runbook; xác nhận port đang listen và TLS/auth vẫn bật.
5. Dùng JMX client thật để kiểm tra read-only MBean, không chỉ TCP reachability.
6. Xác minh từ nguồn không được phép vẫn bị chặn.

**Bài học:** lỗi JMX sau registry lookup thường là **bài toán topology RMI**, không phải một lý do hợp lệ để nới firewall diện rộng.

## 16. Tình huống thực tế 2: collector cần metrics nhưng bị cấp readwrite

**Bối cảnh:** Một hệ thống giám sát cũ dùng tài khoản controlRole vì khi triển khai ban đầu SRE cấp quyền cao để kết nối nhanh. Tài khoản này được lưu trong cấu hình collector, nhiều người có thể xem được.

**Rủi ro:** Nếu credential hoặc collector bị compromise, attacker có thể gọi operation hoặc thay đổi thuộc tính thông qua các MBean cho phép. Dù đường truyền có TLS và firewall chỉ mở đến collector, quyền quá rộng vẫn là lỗ hổng tại principal được tin cậy.

**Cách khắc phục:**

1. Kiểm kê MBean/attribute thực sự cần cho dashboard.
2. Tạo credential monitorRole riêng và chuyển collector sang readonly.
3. Đặt password file, access file và secret của collector trong vùng được bảo vệ.
4. Thử đọc metrics thành công, rồi thử operation cần quyền write trong môi trường test và xác minh bị từ chối.
5. Thu hồi credential readwrite cũ, rotate secrets, hạn chế quyền con người theo quy trình break-glass.
6. Theo dõi sự kiện xác thực thất bại sau rotation và xử lý collector còn dùng credential cũ.

**Bài học:** encryption và network ACL không giải quyết quyền quá mức. **Least privilege** là lớp kiểm soát độc lập.

## 17. Tình huống thực tế 3: mở cổng JMX nhầm ra public Internet

**Bối cảnh:** Một deployment thay đổi security group, khiến TCP 9010/9011 có thể được kết nối từ Internet dù JMX đã bật TLS và xác thực.

### Các việc cần làm ngay

1. **Khép đường mạng ngoài ý định** ở security group/firewall và xác minh từ vị trí ngoài mạng quản trị.
2. Xác định thời gian cửa sổ phơi lộ, danh sách instance/port bị ảnh hưởng và version của JVM/agent.
3. Kiểm tra log ở firewall/VPC flow, bastion, agent và hệ thống giám sát để tìm hoạt động bất thường; nhận biết giới hạn của log JMX nếu chưa có audit.
4. Nếu nghi ngờ credential lộ hoặc đã bị dùng, rotate JMX passwords và các secret liên quan, đồng thời xem khả năng thay đổi MBean hoặc cấu hình.
5. Kiểm tra JVM và ứng dụng có biểu hiện bất thường: thread, MBean state, tiến trình phụ, kết nối outbound, file sửa đổi hoặc thay đổi cấu hình.
6. Khôi phục chính sách least privilege và đặt cảnh báo khi management port bị public trở lại.
7. Ghi nhận incident và kiểm thử lại cả ba lớp: auth, TLS và network ACL.

Không coi sự kiện là vô hại chỉ vì JMX đang yêu cầu mật khẩu. Cần đánh giá cả khả năng khai thác lỗ hổng runtime, brute force, credential reuse, DoS hoặc cấu hình TLS lỗi. Mức độ ứng cứu phải theo chính sách của tổ chức và các bằng chứng thu thập được.

## 18. Vận hành lâu dài: cấp phát, xoay vòng và thu hồi quyền

Bảo mật JMX là quy trình vận hành, không phải một lần thêm thuộc tính JVM:

### Cấp phát mới

- Xác định tên instance, CATALINA_BASE, JDK vendor/version, port registry/RMI, bind address và advertised hostname.
- Chọn mạng quản trị và đúng host monitoring được phép.
- Cấp credential riêng theo role; file chỉ đọc được bởi account Tomcat.
- Cấp TLS server certificate có SAN phù hợp; chuẩn bị chain/truststore của client.
- Áp dụng firewall default deny và giới hạn IPv4/IPv6.
- Chạy acceptance matrix với client được phép và client bị chặn.
- Ghi inventory management endpoint và owner, nhưng không lưu password trong inventory.

### Rotation secret và certificate

- Theo dõi certificate expiration bằng hệ thống quản lý bí mật/chứng chỉ thay vì chờ JConsole lỗi.
- Lập lịch rotation của JMX credential và keystore, phối hợp thay đổi client để tránh khoảng gián đoạn giám sát.
- Kiểm tra xem JDK management agent có nạp lại credential/certificate động hay phải restart tiến trình; không giả định ghi lại file là có hiệu lực ngay.
- Sau rotation, xác minh credential mới hoạt động, credential cũ bị từ chối và monitoring vẫn lấy số liệu.
- Có rollback được kiểm soát nhưng không giữ credential cũ hoạt động vô thời hạn.

### Thu hồi quyền

Khi nhân viên/collector không còn nhu cầu:

1. Thu hồi VPN/bastion/network identity hoặc allowlist nguồn.
2. Xóa/đổi JMX credential và cập nhật access file theo cơ chế áp dụng thực tế.
3. Xác minh phiên truy cập đã đóng hoặc quyền mới đã có hiệu lực.
4. Kiểm tra log truy cập bất thường và cập nhật inventory.

Nếu các thay đổi yêu cầu JVM restart, hãy lên kế hoạch tránh làm gián đoạn ứng dụng production; quản lý JMX không nên trở thành lý do restart không kiểm soát trong giờ cao điểm.

### Khi vô hiệu hóa JMX remote

Nếu hệ thống không còn dùng remote JMX:

- Gỡ các thuộc tính management agent remote khỏi cấu hình khởi động đúng instance.
- Restart theo runbook khi cần và xác minh port không còn LISTEN.
- Đóng các rule firewall cho registry/RMI ports.
- Thu hồi credential/certificate chỉ dùng cho JMX.
- Kiểm tra xem một listener, agent hoặc Manager JMX Proxy khác vẫn còn mở management endpoint hay không.

Không ngừng giám sát quan trọng trước khi có phương án thay thế; có thể chuyển sang local exporter hoặc telemetry đã được bảo mật.

## 19. Checklist hardening trước khi bật remote JMX

1. Xác minh remote JMX có thực sự cần thiết; nếu chỉ cần metrics, cân nhắc exporter cục bộ.
2. Xác định đúng JVM/Tomcat instance, CATALINA_BASE và nguồn JVM options.
3. Không mở JMX/RMI ra public; sử dụng management subnet, VPN hoặc bastion.
4. Cố định cả registry port và RMI server port theo thuộc tính JDK hỗ trợ.
5. Chọn advertised hostname/IP route được; không nhầm java.rmi.server.hostname với bind/firewall.
6. Kiểm tra process thực sự LISTEN trên interface nào và các đường mạng được phép.
7. Bật authenticate=true, dùng password file/JAAS được bảo vệ và mật khẩu mạnh, khác nhau theo role.
8. Cấp readonly cho collector; tách readwrite và hạn chế quyền MBean.
9. Bật TLS cho JMX connector, cấu hình server certificate/truststore hợp lệ.
10. Xác định RMI registry có dùng TLS hay không và client có hỗ trợ secure registry.
11. Khi cần mTLS, xác minh cả client certificate và trust chain hai chiều.
12. Giữ key/password ngoài WAR, Git, command-line output công khai và log không được bảo vệ.
13. Kiểm tra file owner/permissions và ACL hệ điều hành, gồm quyền của thư mục chứa secret.
14. Kiểm thử positive: client hợp lệ truy cập được MBean chỉ đọc dự kiến.
15. Kiểm thử negative: sai credential, certificate không tin cậy, role readonly viết bị chặn, nguồn ngoài allowlist bị chặn.
16. Kiểm chứng client hoàn tất cả registry lookup và RMI server connection, không chỉ port scan.
17. Kiểm tra riêng Manager JMX Proxy Servlet hoặc các JMX listener bổ sung nếu được cài.
18. Theo dõi hoạt động auth bất thường, certificate expiration, cổng quản trị mới bị public và việc collector mất kết nối.
19. Có runbook rotation, thu hồi quyền, restart, rollback và xử lý incident.
20. Rà soát sau mỗi lần nâng cấp JDK, Tomcat, service wrapper, monitoring client hoặc thay đổi network topology.

## 20. Tài liệu tham khảo

- Oracle Java Management Extensions (JMX) Technology: https://docs.oracle.com/javase/8/docs/technotes/guides/jmx/
- Oracle Java Management and Monitoring (JMX remote management agent): https://docs.oracle.com/javase/8/docs/technotes/guides/management/agent.html
- OpenJDK/JDK documentation về monitoring và management của đúng nhánh JDK đang chạy: https://docs.oracle.com/en/java/javase/21/management/
- Apache Tomcat 10.1 Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 Manager App How-To (JMX Proxy Servlet và các role): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat SSL/TLS Configuration: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html

Những đường dẫn trên giúp tra cứu mô hình JMX/JDK và các bề mặt quản trị Tomcat. Với remote JMX, cần ưu tiên **tài liệu của JVM/JDK vendor đang sử dụng** vì các thuộc tính com.sun.management.* thuộc cơ chế management agent của JVM, không phải toàn bộ là API ổn định chung cho mọi JVM. Đồng thời kiểm tra phiên bản, cập nhật bảo mật và cơ chế khởi động Tomcat của môi trường hiện tại trước khi triển khai.

## Kết luận

**Remote JMX là quyền truy cập vào management plane của Tomcat/JVM, không phải một cổng metrics vô hại.** Một thiết kế an toàn phải kết hợp: **xác thực JMX và phân quyền tối thiểu**, **TLS với certificate và truststore được xác minh**, và **giới hạn network đến những client quản trị được phê duyệt**. Do remote JMX thường dùng RMI registry cộng với RMI server, cần hiểu cả hai port, địa chỉ quảng bá trong stub và đường đi qua firewall/VPN/tunnel. Cuối cùng, hãy kiểm thử từ client thực tế cả ca được phép và bị từ chối, theo dõi chứng chỉ/credential trong suốt vòng đời và kiểm toán riêng những endpoint quản trị khác như Tomcat Manager JMX Proxy. Chỉ xem JMX là đã bảo vệ khi các bằng chứng vận hành xác nhận **không ai ngoài phạm vi được phê duyệt có thể kết nối và thực hiện thao tác vượt quyền**.
