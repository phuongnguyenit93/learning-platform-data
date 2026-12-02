# Thư viện native, OpenSSL và đối chiếu hỗ trợ theo phiên bản

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Phân biệt Apache Portable Runtime (APR), Tomcat Native (tcnative), OpenSSL và JSSE.
- Giải thích cách Tomcat sử dụng thư viện native để cung cấp TLS bằng OpenSSL.
- Phân biệt APR/native Connector đời cũ với NIO/NIO2 Connector dùng OpenSSL qua Tomcat Native 2.x.
- Đối chiếu nhánh Tomcat, nhánh Tomcat Native, phiên bản Java và khả năng của connector trước khi cài đặt.
- Nhận biết thay đổi quan trọng giữa Tomcat 9.0, 9.1, 10.1 và 11.0 liên quan đến APR/native.
- Cài đặt, cấu hình, xác minh và cập nhật thư viện native trên Linux và Windows.
- Chẩn đoán lỗi nạp thư viện, sai kiến trúc CPU, thiếu dependency, không khởi tạo được OpenSSL và cấu hình TLS không tương thích.

## 2. Bốn thành phần thường bị nhầm lẫn

Khi nói Tomcat dùng OpenSSL hoặc native library, cần tách bốn khái niệm:

| Thành phần | Vai trò |
|---|---|
| APR (Apache Portable Runtime) | Thư viện C cung cấp giao diện nhất quán cho một số khả năng của hệ điều hành như socket, polling và các thao tác native |
| Tomcat Native (tcnative) | Lớp tích hợp JNI giúp Tomcat gọi thư viện native; tùy nhánh phiên bản, nó có thể tích hợp APR và OpenSSL hoặc chỉ cung cấp phần tích hợp OpenSSL cần cho NIO/NIO2 |
| OpenSSL | Thư viện mật mã và TLS xử lý handshake, cipher, chứng chỉ và các thao tác mã hóa |
| JSSE | API và implementation TLS của Java; Tomcat có thể dùng JSSE mặc định mà không cần cài Tomcat Native |

APR không phải OpenSSL. Tomcat Native cũng không phải một phiên bản Tomcat. OpenSSL không thay thế toàn bộ servlet container. Chúng là các lớp thành phần có nhiệm vụ riêng.

~~~mermaid
flowchart TD
    TOMCAT[Apache Tomcat]
    CONNECTOR[HTTP NIO / NIO2 Connector]
    APRCONNECTOR[APR / Native Connector legacy]
    JSSE[Java JSSE]
    NATIVE[Tomcat Native JNI]
    APR[APR library]
    OPENSSL[OpenSSL library]
    TOMCAT --> CONNECTOR
    TOMCAT --> APRCONNECTOR
    CONNECTOR --> JSSE
    CONNECTOR --> NATIVE
    NATIVE --> OPENSSL
    APRCONNECTOR --> NATIVE
    NATIVE --> APR
    NATIVE --> OPENSSL
~~~

Sơ đồ mô tả các nhánh tích hợp ở mức khái niệm. Tổ hợp thực tế phụ thuộc phiên bản Tomcat và Tomcat Native. Đặc biệt, Tomcat Native 2.x giữ phần tích hợp OpenSSL cho NIO/NIO2; nó không cung cấp APR HTTP/AJP Connector như nhánh Native 1.3 dùng với Tomcat 9.0.

## 3. Vì sao Tomcat cần thư viện native?

Tomcat chạy trên JVM và có thể xử lý HTTP, HTTPS hoàn toàn bằng các thành phần Java. NIO và NIO2 Connector có thể dùng JSSE của Java để thực hiện TLS. Đây là lựa chọn đơn giản vì không phải cài thêm thư viện native, không cần quản lý ABI hoặc dependency C/C++ bên ngoài JVM.

Tomcat Native cung cấp thêm một con đường để dùng OpenSSL. OpenSSL có thể có bộ thuật toán, chính sách mật mã, khả năng tương thích phần cứng hoặc đặc tính hiệu năng khác với provider JSSE của JVM. Kết quả thực tế phụ thuộc CPU, hệ điều hành, Java, OpenSSL, cấu hình TLS và kiểu tải; không thể kết luận OpenSSL luôn nhanh hơn JSSE.

Ở các thế hệ Tomcat cũ, APR còn cung cấp một loại Connector riêng. Connector này dùng native socket/polling và OpenSSL. Kiến trúc APR Connector đã bị thu hẹp và loại bỏ ở các nhánh Tomcat mới. Vì vậy, khi đọc tài liệu cũ, cần phân biệt hướng dẫn cho APR Connector với hướng dẫn hiện tại về NIO/NIO2 + OpenSSL.

### 3.1. Lợi ích và chi phí

| Khía cạnh | JSSE thuần Java | NIO/NIO2 + OpenSSL qua Native |
|---|---|---|
| Cài đặt | Có sẵn cùng Java runtime | Cần thư viện native tương thích và dependency hệ điều hành |
| TLS provider | Provider JSSE của JVM | OpenSSL được tích hợp qua JNI |
| Cập nhật mật mã | Theo bản vá Java/provider | Phải quản lý thêm phiên bản OpenSSL và Tomcat Native |
| Phụ thuộc kiến trúc | Chủ yếu phụ thuộc Java runtime | Phụ thuộc OS, CPU architecture, ABI và thư viện native |
| Cấu hình chứng chỉ | Kiểu JSSE, thường dùng keystore | Có thể dùng kiểu cấu hình OpenSSL với PEM; cũng có thể dùng kiểu JSSE tùy implementation |
| Hiệu năng | Phụ thuộc JVM và provider | Có thể có lợi thế trong một số tải; phải benchmark trên hệ thống thật |
| Vận hành | Ít thành phần hơn | Cần kiểm kê, vá lỗi, xác minh load path và tương thích phiên bản |

Native không phải yêu cầu bắt buộc để bật HTTPS. Nếu JSSE đáp ứng yêu cầu bảo mật và tải, giữ cấu hình Java thuần có thể giảm độ phức tạp vận hành.

## 4. Ba cách triển khai TLS trên Tomcat

### 4.1. NIO/NIO2 dùng JSSE

NIO và NIO2 Connector có thể dùng JSSE của Java. Đây là lựa chọn mặc định phổ biến khi Tomcat không có OpenSSL implementation được kích hoạt.

Ví dụ:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/server.p12"
            certificateKeystorePassword="replace-with-secret"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Ví dụ dùng kiểu cấu hình JSSE với PKCS12 keystore. Password là giá trị minh họa; trong môi trường thật cần lấy secret từ cơ chế quản lý bí mật phù hợp và hạn chế quyền đọc keystore.

### 4.2. NIO/NIO2 dùng OpenSSL qua Tomcat Native

Với Native được cài và nạp thành công, Tomcat có thể dùng OpenSSL implementation cho NIO/NIO2. Có thể chỉ định implementation tường minh:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig>
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Đây là kiểu cấu hình OpenSSL với file PEM. Không trộn thuộc tính keystore của JSSE và thuộc tính file PEM của OpenSSL trong cùng một SSLHostConfig/Certificate. Cấu hình TLS cụ thể cần đối chiếu HTTP Connector Configuration Reference của đúng phiên bản.

Tomcat cũng có thể tự chọn implementation khi dùng protocol tổng quát HTTP/1.1. Nếu cần hành vi có thể dự đoán giữa các môi trường, hãy khai báo protocol và sslImplementationName rõ ràng, sau đó xác minh implementation thực sự trong log.

### 4.3. Tomcat 11 dùng OpenSSL qua Java FFM

Tomcat 11 hỗ trợ thêm OpenSSL implementation thông qua Java Foreign Function and Memory API (FFM). Cách này dùng OpenSSL từ Java mà không cần Tomcat Native JNI, với điều kiện runtime Java hỗ trợ FFM theo yêu cầu của Tomcat, hiện là Java 25 trở lên.

Ví dụ:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation">
    <SSLHostConfig>
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Có thể đăng ký OpenSSLLifecycleListener ở cấp Server để bật OpenSSL FFM cho các Connector thay vì chỉ định implementation ở từng Connector:

~~~xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />
~~~

OpenSSL FFM là lựa chọn riêng của Tomcat 11 và Java 25+. Không áp dụng ví dụ này cho Tomcat 9 hoặc 10.1. Nếu dùng Tomcat Native, implementation class và listener tương ứng là OpenSSLImplementation và AprLifecycleListener.

## 5. Native 1.3 và Native 2.0 khác nhau thế nào?

Hai nhánh Native có phạm vi hỗ trợ khác nhau:

| Đặc điểm | Tomcat Native 1.3.x | Tomcat Native 2.0.x |
|---|---|---|
| Mục tiêu lịch sử | APR và tích hợp native rộng hơn | Tập trung vào tích hợp OpenSSL với NIO/NIO2 |
| APR HTTP/HTTPS Connector | Có trong các Tomcat tương thích, tiêu biểu Tomcat 9.0 | Không cung cấp |
| APR AJP Connector | Có trong các Tomcat tương thích, tiêu biểu Tomcat 9.0 | Không cung cấp |
| NIO/NIO2 + OpenSSL | Có thể sử dụng | Là mục đích hỗ trợ chính |
| Tomcat 10.1/11 | Hỗ trợ phần Native cần cho OpenSSL; không có APR Connector | Hỗ trợ OpenSSL cho NIO/NIO2 |
| Hướng nâng cấp | Nhánh 1.3.x đã có lịch kết thúc hỗ trợ | Nhánh hiện tại dành cho tích hợp OpenSSL lâu dài |

Native 2.0 không phải một bản nâng cấp tương thích chức năng hoàn toàn cho APR Connector. Nếu ứng dụng đang khai báo Http11AprProtocol hoặc AJP APR, chỉ thay file thư viện bằng Native 2.0 sẽ không làm Connector cũ tiếp tục hoạt động. Cần chuyển sang NIO/NIO2 Connector hoặc NIO AJP nếu AJP vẫn thực sự cần.

### 5.1. Native 1.3.x

Native 1.3.x cung cấp JNI bindings cho APR và OpenSSL. Với Tomcat 9.0, nó có thể được dùng cho APR HTTP/HTTPS/AJP Connector và cho tích hợp OpenSSL với NIO/NIO2.

Native 1.3.x vẫn có các bản phát hành trong năm 2026, nhưng Apache đã công bố kết thúc hỗ trợ nhánh 1.3.x vào ngày 31-03-2027. Sau ngày này, lỗi chỉ ảnh hưởng 1.3.x sẽ khó được xử lý và báo cáo lỗ hổng bảo mật sẽ không còn được kiểm tra trên nhánh này. Vì vậy, hệ thống mới không nên thiết kế phụ thuộc dài hạn vào APR Connector.

### 5.2. Native 2.0.x

Native 2.0.x giữ phần cần thiết để Tomcat sử dụng OpenSSL với NIO và NIO2 Connector. Nhánh này không cung cấp APR HTTP/AJP Connector.

Quá trình build Native 2.0 vẫn cần APR library, OpenSSL libraries và JDK headers theo hướng dẫn build chính thức. Điều đó không có nghĩa Tomcat 10.1/11 đang chạy APR Connector; dependency build của thư viện và loại Connector được Tomcat hỗ trợ là hai câu hỏi khác nhau.

### 5.3. Không nhầm phiên bản Native với phiên bản OpenSSL

Một log như:

~~~text
Loaded Apache Tomcat Native library [2.0.17] using APR version [1.7.6].
OpenSSL successfully initialized [OpenSSL 3.x.y ...]
~~~

chứa ít nhất ba thông tin riêng:

- 2.0.17 là phiên bản Tomcat Native.
- 1.7.6 là phiên bản APR được báo cáo trong môi trường native.
- 3.x.y là phiên bản OpenSSL thực sự được khởi tạo.

Không thể suy ra phiên bản OpenSSL chỉ từ số phiên bản Tomcat Native. Cũng không thể suy ra Tomcat đang dùng APR Connector chỉ vì log cho biết đã nạp APR hoặc Tomcat Native.

## 6. Đối chiếu hỗ trợ theo nhánh Tomcat

Các mốc dưới đây phản ánh tài liệu Apache tại ngày 28-11-2026. Cần kiểm tra lại tài liệu migration và changelog của đúng bản vá trước khi triển khai, vì mức Native tối thiểu có thể tăng trong các bản phát hành mới.

| Nhánh Tomcat | Java tối thiểu | Hỗ trợ Native và TLS | APR HTTP/AJP Connector |
|---|---:|---|---|
| 9.0.x | Java 8 | Native 1.3.x hoặc 2.0.x; từ Tomcat 9.0.114 yêu cầu tối thiểu Native 1.3.4 hoặc 2.0.12 | Có trong nhánh 9.0; đã ở giai đoạn chuyển đổi và cần kế hoạch rời bỏ |
| 9.1.x | Theo yêu cầu của nhánh khi phát hành | Dự kiến tiếp tục NIO/NIO2 + OpenSSL qua Native 2.0.x | Không có |
| 10.1.x | Java 11 | Native 1.3.x hoặc 2.0.x; từ Tomcat 10.1.51 yêu cầu tối thiểu Native 1.3.4 hoặc 2.0.12 | Đã bị loại bỏ |
| 11.0.x | Java 17 | Native 1.3.x hoặc 2.0.x; từ Tomcat 11.0.16 yêu cầu tối thiểu Native 1.3.4 hoặc 2.0.12. Có thêm OpenSSL FFM trên Java 25+ | Không có |

Tomcat 10.1 loại APR Connector từ giai đoạn 10.1.0-M5. Tomcat 11 kế thừa trạng thái này. Nhánh Tomcat 9.1 được Apache công bố là nhánh tiếp nối sau khi 9.0 hết hỗ trợ; APR/native HTTP, HTTPS và AJP Connector sẽ không có trong 9.1. NIO/NIO2 + OpenSSL qua Native 2.0 vẫn được hỗ trợ.

### 6.1. Mốc hỗ trợ Native tối thiểu

Các mốc migration guide được công bố:

| Nhánh Tomcat | Mốc bắt đầu áp dụng mức tối thiểu | Native 1.3.x tối thiểu | Native 2.0.x tối thiểu |
|---|---|---:|---:|
| 9.0.x | 9.0.114 | 1.3.4 | 2.0.12 |
| 10.1.x | 10.1.51 | 1.3.4 | 2.0.12 |
| 11.0.x | 11.0.16 | 1.3.4 | 2.0.12 |

Đây là mức tối thiểu được Tomcat công bố cho các bản từ mốc tương ứng. Với bản cũ hơn, phải đọc migration guide của đúng phiên bản. Mức tối thiểu không đồng nghĩa với phiên bản được khuyến nghị hiện tại; nên dùng bản Native ổn định còn được hỗ trợ và tương thích với bản Tomcat đang triển khai.

### 6.2. Trạng thái hỗ trợ Native 1.3.x

Apache đã công bố Native 1.3.x kết thúc hỗ trợ vào ngày 31-03-2027. Tomcat 9.0.x cũng có lịch kết thúc hỗ trợ cùng ngày. Đây là hai mốc vòng đời riêng nhưng có liên quan khi vận hành APR Connector.

Tomcat 9.1 dự kiến tiếp tục hỗ trợ Native 2.0.x cho NIO/NIO2 + OpenSSL, nhưng không hỗ trợ Native 1.3.x và không có APR Connector. Nếu đang sử dụng APR Connector trên Tomcat 9.0, hãy lập kế hoạch chuyển đổi trước khi nâng nhánh.

## 7. Ma trận lựa chọn theo nhu cầu

| Nhu cầu | Lựa chọn nên đánh giá |
|---|---|
| Chỉ cần HTTPS, không có yêu cầu đặc biệt về OpenSSL | NIO/NIO2 + JSSE |
| Cần OpenSSL nhưng muốn giữ NIO/NIO2 | Tomcat Native 2.0.x + OpenSSL |
| Chạy Tomcat 11 trên Java 25+ và muốn tránh JNI | OpenSSL FFM của Tomcat 11 |
| Hệ thống Tomcat 9.0 cũ đang dùng APR Connector | Lập kế hoạch chuyển sang NIO/NIO2; chọn JSSE hoặc Native 2.0 cho OpenSSL |
| Dự định nâng từ Tomcat 9.0 lên 10.1/11 | Bỏ cấu hình APR Connector, chuyển sang NIO/NIO2 và rà soát TLS attributes |
| Muốn dùng AJP | Ưu tiên NIO AJP nếu thật sự cần; không phụ thuộc APR AJP Connector |

Nếu TLS được kết thúc tại reverse proxy hoặc load balancer, Tomcat có thể chỉ nhận HTTP từ lớp nội bộ. Trong trường hợp đó, không nhất thiết cài OpenSSL hoặc Tomcat Native trên Tomcat; cần cấu hình đúng forwarded headers và bảo vệ đường truyền giữa proxy với Tomcat theo kiến trúc bảo mật.

## 8. Cài đặt Tomcat Native trên Linux

### 8.1. Kiểm tra dependency

Đối với build Native 2.0, tài liệu Apache yêu cầu APR library, OpenSSL libraries và JDK. Trên Debian/Ubuntu, tên package thường có dạng:

~~~sh
sudo apt-get update
sudo apt-get install build-essential libapr1-dev libssl-dev openjdk-17-jdk
~~~

Trên hệ RPM, package tương ứng thường có dạng:

~~~sh
sudo dnf install gcc make apr-devel openssl-devel java-17-openjdk-devel
~~~

Chọn JDK phù hợp với môi trường build và Tomcat. Các tên package có thể khác theo bản phân phối và repository. Trước khi build, kiểm tra phiên bản APR/OpenSSL đã cài và header development tương ứng.

### 8.2. Build thư viện

Tomcat binary distribution có thể chứa source archive tomcat-native.tar.gz trong thư mục bin. Sau khi giải nén, chạy configure với đường dẫn JDK, APR và OpenSSL phù hợp:

~~~sh
./configure \
  --with-apr=/usr/bin/apr-1-config \
  --with-java-home=/usr/lib/jvm/java-17-openjdk \
  --with-ssl=yes \
  --prefix=/opt/apache-tomcat

make
sudo make install
~~~

Đây là ví dụ cho Native 2.0 trên Linux. Đường dẫn JAVA_HOME, apr-1-config và CATALINA_HOME phải thay theo máy. Configure có thể tự phát hiện một số vị trí cài đặt tiêu chuẩn; dùng ./configure --help để xem các tùy chọn của source đang build.

Thư viện thường được cài dưới CATALINA_HOME/lib. Không copy một binary build trên máy khác nếu chưa xác minh ABI, libc, OpenSSL, APR, JDK headers và kiến trúc CPU tương thích.

### 8.3. Loader path

Nếu dynamic loader không tìm thấy shared library, có thể thêm thư mục chứa Native vào LD_LIBRARY_PATH trong môi trường service:

~~~sh
export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$CATALINA_HOME/lib"
~~~

Với production, nên ưu tiên cấu hình linker cache hoặc service environment rõ ràng thay vì đặt biến toàn cục cho mọi tiến trình. Trên hệ Linux dùng ldconfig, có thể khai báo thư mục thư viện trong file cấu hình linker rồi chạy ldconfig theo chính sách hệ điều hành.

Kiểm tra dependency:

~~~sh
ldd "$CATALINA_HOME/lib/libtcnative-2.so"
file "$CATALINA_HOME/lib/libtcnative-2.so"
~~~

Nếu ldd hiển thị not found, cần cài hoặc trỏ đúng thư viện runtime còn thiếu. Không tạo symlink giả từ một phiên bản OpenSSL sang tên thư viện khác chỉ để bỏ qua lỗi loader; ABI có thể không tương thích.

## 9. Cài đặt trên Windows

Tomcat Native cung cấp binary Windows cho tcnative-2. Tệp DLL phải khớp kiến trúc của JVM đang chạy Tomcat:

- JVM 64-bit cần DLL 64-bit.
- JVM 32-bit cần DLL 32-bit.
- Các DLL phụ thuộc như OpenSSL và APR phải có mặt và tương thích nếu bản phát hành sử dụng shared libraries.

Native 2.0 documentation hướng dẫn đặt tcnative-2.dll ở CATALINA_HOME/bin hoặc thêm thư mục chứa thư viện vào PATH. Một số gói Windows được build tĩnh và bao gồm APR/OpenSSL trong DLL; môi trường production có yêu cầu vá riêng thư viện nên cân nhắc gói shared DLL để có thể cập nhật các thành phần native theo security bulletin.

Kiểm tra kiến trúc JVM:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'os.arch|java.home'
~~~

Kiểm tra vị trí DLL:

~~~powershell
Get-ChildItem -Path $env:CATALINA_HOME -Filter 'tcnative-2.dll' -Recurse
where.exe tcnative-2.dll
~~~

Nếu có Visual Studio Build Tools, có thể dùng dumpbin /DEPENDENTS để xem DLL phụ thuộc. Khi lỗi chỉ xuất hiện trên Windows service, cần kiểm tra PATH của service process; PATH trong terminal đăng nhập của quản trị viên không nhất thiết giống PATH của service.

## 10. Cấu hình listener và Connector

### 10.1. AprLifecycleListener cho Tomcat Native

Tomcat sử dụng AprLifecycleListener để khởi tạo và quản lý tích hợp Native. Cấu hình trong server.xml có thể có dạng:

~~~xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />
~~~

Listener này cho phép Tomcat nạp thư viện Native nếu tìm thấy và tương thích. Tuy nhiên, sự hiện diện của listener không đồng nghĩa Tomcat đang dùng APR Connector. Trên Tomcat 10.1 và 11, Native được dùng cho OpenSSL với NIO/NIO2.

### 10.2. Chọn OpenSSL implementation cho NIO

Ví dụ Connector HTTPS NIO dùng OpenSSL:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Connector NIO2 có thể dùng cùng OpenSSL implementation, nếu phiên bản Tomcat hỗ trợ và cấu hình protocol tương ứng. Đối chiếu tài liệu SSL/TLS và HTTP Connector của nhánh đang dùng.

### 10.3. APR Connector legacy trên Tomcat 9.0

Với hệ thống Tomcat 9.0 cũ đang dùng APR Connector, cấu hình có thể chứa:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11AprProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    SSLCertificateFile="${catalina.base}/conf/tls/server.crt"
    SSLCertificateKeyFile="${catalina.base}/conf/tls/server.key" />
~~~

Đây là cấu hình legacy để nhận diện khi đọc hệ thống cũ, không phải mẫu cho Tomcat 10.1/11. Khi chuyển sang NIO/NIO2 + OpenSSL, phải dùng đúng thuộc tính SSLHostConfig và kiểu cấu hình OpenSSL được tài liệu của phiên bản đích hỗ trợ.

## 11. Xác minh Native và OpenSSL đã được nạp

Không kết luận chỉ dựa trên việc file .so hoặc .dll tồn tại. Cần xác minh từ log khởi động và từ Connector thực tế.

### 11.1. Log khởi động

Khi Native được nạp và OpenSSL khởi tạo thành công, log thường có thông tin tương tự:

~~~text
Loaded Apache Tomcat Native library [2.0.x] using APR version [1.7.x].
OpenSSL successfully initialized [OpenSSL 3.x.y ...]
~~~

Phiên bản thực tế có thể khác. Nếu chỉ thấy cảnh báo không tìm thấy Native nhưng Tomcat tiếp tục khởi động, Connector có thể đã quay về JSSE mặc định. Điều này có thể hoàn toàn hợp lệ nếu đó là cấu hình mong muốn; nếu yêu cầu bắt buộc OpenSSL thì phải xem đây là lỗi triển khai.

### 11.2. Script version

Các bản Tomcat mới có script version.sh trên Linux và version.bat trên Windows để hiển thị thông tin phiên bản runtime, bao gồm Tomcat, APR, Native và OpenSSL nếu nhận diện được. Ví dụ:

~~~sh
"$CATALINA_HOME/bin/version.sh"
~~~

~~~bat
"%CATALINA_HOME%\bin\version.bat"
~~~

Nội dung đầu ra tùy phiên bản. Một số bản có thể cảnh báo mức Native không tương thích hoặc thấp hơn mức tối thiểu.

### 11.3. Kiểm tra TLS từ client

Kiểm tra handshake và SNI:

~~~sh
openssl s_client -connect example.com:8443 -servername example.com -tls1_2
openssl s_client -connect example.com:8443 -servername example.com -tls1_3
~~~

Kiểm tra response HTTP:

~~~sh
curl -vk https://example.com:8443/
~~~

Không dùng -k trong bài kiểm tra xác nhận chứng chỉ production cuối cùng vì tùy chọn này bỏ qua xác minh trust chain và hostname. Sau khi kiểm tra sơ bộ, hãy chạy lại mà không có -k với CA trust phù hợp.

## 12. Đối chiếu TLS provider và cấu hình chứng chỉ

JSSE và OpenSSL có thể dùng các kiểu cấu hình chứng chỉ khác nhau:

| Implementation | Ví dụ nguồn khóa/chứng chỉ | Ghi chú |
|---|---|---|
| JSSE | JKS, PKCS12 hoặc PKCS11 keystore | Thuộc tính certificateKeystoreFile và certificateKeystorePassword |
| OpenSSL | PEM private key, certificate và chain | Thuộc tính certificateKeyFile, certificateFile và certificateChainFile |
| OpenSSL FFM trên Tomcat 11 | PEM theo OpenSSL configuration style | Cần Java 25+ và OpenSSL FFM implementation |

Không trộn các thuộc tính của hai kiểu trong cùng một Certificate/SSLHostConfig. Hãy xác định implementation trước, sau đó dùng đúng cấu hình.

OpenSSL và JSSE cũng có thể khác nhau về danh sách cipher, protocol, provider và chính sách mật mã. Không sao chép cấu hình cipher từ máy khác mà chưa xác minh OpenSSL version, Java security properties, policy FIPS và khả năng của client.

## 13. Nâng cấp và chuyển đổi từ APR Connector

Nếu đang chạy Tomcat 9.0 với APR HTTP/HTTPS/AJP Connector, hãy lập kế hoạch chuyển đổi:

1. Kiểm kê các Connector đang khai báo và protocol class thực tế.
2. Ghi lại các thuộc tính APR riêng như certificate file, SSL protocol, client authentication, socket options và AJP settings.
3. Chọn NIO/NIO2 + JSSE hoặc NIO/NIO2 + OpenSSL qua Native 2.0.
4. Chuyển cấu hình TLS sang cấu trúc SSLHostConfig/Certificate và dùng đúng kiểu JSSE hoặc OpenSSL.
5. Nếu dùng AJP, đánh giá có còn cần AJP không; nếu có, dùng NIO AJP Connector ở nhánh hỗ trợ.
6. Cài đúng phiên bản Native và dependency theo minimum version của nhánh Tomcat đích.
7. Kiểm thử TLS handshake, SNI, certificate chain, client certificate, cipher, HTTP/2 nếu bật và AJP nếu còn dùng.
8. Chạy benchmark và kiểm thử tải trước khi đưa vào production.
9. Triển khai theo từng node, quan sát log và metric, giữ phương án rollback.

Tomcat 10.1 đã loại bỏ APR Connector; Tomcat 11 không có APR Connector. Tomcat 9.1 cũng được công bố sẽ không cung cấp APR/native HTTP, HTTPS và AJP Connector. Do đó, migration khỏi APR Connector cần được xem là công việc kiến trúc khi nâng nhánh, không phải chỉ là cập nhật DLL/SO.

## 14. Bảo trì và bảo mật thư viện native

Native library chạy trong cùng tiến trình với JVM. Lỗi memory corruption, lỗi ABI hoặc lỗ hổng trong OpenSSL có thể ảnh hưởng toàn bộ tiến trình Tomcat. Quy trình bảo trì cần quản lý đồng thời Tomcat, Tomcat Native, APR và OpenSSL.

- Theo dõi security advisories của Apache Tomcat Native, Apache Tomcat và OpenSSL.
- Cập nhật Native và OpenSSL theo mức tối thiểu/tương thích của Tomcat branch.
- Với Windows DLL liên kết tĩnh, cập nhật gói DLL mới khi OpenSSL bên trong cần vá.
- Với shared libraries, xác định chính xác thư viện runtime mà tiến trình service nạp; cập nhật package và restart theo quy trình.
- Không thay thư viện native trong lúc Tomcat đang chạy rồi giả định JVM sẽ nạp bản mới.
- Ghi nhận checksum, nguồn binary, phiên bản compiler, kiến trúc CPU và dependency.
- Giữ bản build có thể tái lập hoặc dùng package chính thức của hệ điều hành/Apache.
- Kiểm thử trên staging trước khi cập nhật production.
- Không bật FIPS mode hoặc OpenSSL provider đặc biệt nếu chưa xác minh yêu cầu chứng nhận và cấu hình tương ứng.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Tomcat báo không tìm thấy Native | Sai thư mục, sai tên file, loader path không có thư viện | Kiểm tra CATALINA_HOME/lib, bin, LD_LIBRARY_PATH hoặc PATH |
| UnsatisfiedLinkError | Sai kiến trúc, thiếu dependency native hoặc ABI không tương thích | Kiểm tra x86/x64, ldd, dumpbin /DEPENDENTS và phiên bản thư viện |
| Native nạp được nhưng OpenSSL không khởi tạo | OpenSSL runtime không tương thích, thiếu symbol hoặc lỗi provider | Đọc log AprLifecycleListener, xác minh OpenSSL runtime và build options |
| Connector HTTPS chạy nhưng không dùng OpenSSL | Implementation tự động chọn JSSE hoặc sslImplementationName chưa đúng | Kiểm tra log và khai báo implementation tường minh |
| SSLHostConfig báo thuộc tính không hợp lệ | Trộn kiểu JSSE và OpenSSL hoặc dùng thuộc tính từ phiên bản khác | Đối chiếu HTTP Connector Reference đúng nhánh |
| APR Connector không khởi động trên Tomcat 10.1/11 | Connector đã bị loại bỏ | Chuyển sang NIO/NIO2; chọn JSSE hoặc OpenSSL |
| Native 2.0 không chạy với Http11AprProtocol | Native 2.0 không cung cấp APR Connector | Dùng NIO/NIO2 Connector với OpenSSL hoặc JSSE |
| Bản vá Tomcat mới cảnh báo Native quá cũ | Phiên bản Native thấp hơn mức tối thiểu của nhánh | Đọc migration guide và nâng Native lên phiên bản tương thích |
| TLS handshake thất bại | Certificate chain, hostname/SNI, protocol hoặc cipher không tương thích | Dùng openssl s_client, kiểm tra chain, SNI, TLS version và server log |
| Linux chạy được nhưng Windows service lỗi | PATH của service khác terminal, DLL sai kiến trúc hoặc thiếu DLL phụ thuộc | Kiểm tra service environment, executable path và dependency |
| Lỗi chỉ xuất hiện sau khi nâng OpenSSL | Cipher/provider mặc định hoặc API thay đổi | Đọc release notes, kiểm thử cipher, certificate và client tương thích |

Khi điều tra, hãy lưu lại phiên bản Tomcat, Java, Native, APR, OpenSSL, OS và kiến trúc CPU. Một thông báo lỗi đơn lẻ thường chưa đủ để xác định thành phần không tương thích.

## 16. Ví dụ chọn cấu hình theo phiên bản

### Tình huống A: Tomcat 9.0 hiện tại đang dùng APR HTTPS

Hệ thống đang khai báo Http11AprProtocol và Native 1.3.x. Có thể tiếp tục vận hành trong thời gian nhánh còn được hỗ trợ, nhưng cần lên kế hoạch chuyển sang NIO/NIO2. Nếu muốn giữ OpenSSL, chọn Native 2.0.x và kiểm thử cấu hình TLS mới. Nếu không có yêu cầu riêng về OpenSSL, NIO + JSSE là đường chuyển đổi ít dependency hơn.

### Tình huống B: Tomcat 10.1 hoặc 11 mới triển khai

Không khai báo Http11AprProtocol. Chọn NIO hoặc NIO2. Dùng JSSE nếu đáp ứng chính sách bảo mật; nếu cần OpenSSL thì dùng Native 2.0.x. Trên Tomcat 11 chạy Java 25+, có thể đánh giá OpenSSL FFM để tránh JNI, sau khi kiểm tra tương thích hệ điều hành và thư viện OpenSSL.

### Tình huống C: TLS kết thúc tại reverse proxy

Nếu reverse proxy đã xử lý chứng chỉ, TLS handshake và cipher policy, Tomcat phía sau có thể chỉ cần HTTP Connector trên mạng nội bộ được bảo vệ. Không cài Native chỉ để “có OpenSSL” nếu Tomcat không thực hiện TLS. Cần cấu hình proxy metadata đúng cách và bảo vệ kết nối giữa proxy với Tomcat.

## 17. Checklist triển khai production

- Xác định Tomcat branch và Java runtime đang dùng.
- Xác định connector là NIO, NIO2 hay APR legacy.
- Xác định TLS kết thúc ở Tomcat hay reverse proxy.
- Chọn JSSE, Native/OpenSSL hoặc OpenSSL FFM theo phiên bản.
- Đối chiếu minimum Native version của bản vá Tomcat.
- Xác minh Native 1.3.x còn trong thời hạn hỗ trợ nếu đang dùng.
- Kiểm tra APR, OpenSSL, JDK headers và CPU architecture trước khi build/cài.
- Kiểm tra library path và dependency của SO/DLL.
- Dùng đúng listener và sslImplementationName.
- Không trộn JSSE attributes với OpenSSL attributes.
- Kiểm thử certificate chain, SNI, TLS 1.2/1.3, cipher và client certificate nếu có.
- Xác minh log cho thấy đúng TLS implementation đã được nạp.
- Cập nhật Native/OpenSSL theo security advisories.
- Có kế hoạch chuyển APR Connector sang NIO/NIO2 khi nâng nhánh.
- Benchmark tải thực tế và chuẩn bị rollback.

## 18. Kết luận

Tomcat có thể xử lý TLS bằng JSSE thuần Java hoặc OpenSSL. Tomcat Native là cầu nối JNI tới các thư viện native; APR là runtime portability library, còn OpenSSL là thư viện mật mã/TLS. Cần phân biệt Native 1.3 với Native 2.0 vì phạm vi Connector khác nhau: Native 1.3 còn hỗ trợ APR Connector ở các phiên bản Tomcat tương thích, trong khi Native 2.0 tập trung vào OpenSSL cho NIO/NIO2.

Tomcat 10.1 và 11 đã loại bỏ APR Connector; Tomcat 9.1 cũng sẽ không có APR/native HTTP, HTTPS và AJP Connector. Tomcat 11 còn có lựa chọn OpenSSL FFM trên Java 25+. Việc chọn thư viện phải dựa trên Tomcat branch, Java version, Native minimum, OpenSSL runtime, OS và connector thực tế. Sau khi cài đặt, hãy xác minh từ startup log và TLS handshake thay vì chỉ dựa vào việc file thư viện có mặt trên đĩa.

## 19. Tài liệu tham khảo chính thức

- Apache Tomcat - Which Version Do I Want?: https://tomcat.apache.org/whichversion.html
- Apache Tomcat Native 2.0 documentation: https://tomcat.apache.org/native-doc/
- Apache Tomcat Native 1.3 documentation: https://tomcat.apache.org/native-1.3-doc/
- End of support for Tomcat Native 1.3.x: https://tomcat.apache.org/tomcat-native-1.3.x-eos.html
- End of support for Tomcat 9.0.x: https://tomcat.apache.org/tomcat-9.0.x-eos.html
- Tomcat 9.0 migration guide: https://tomcat.apache.org/migration-9.html
- Tomcat 10.1 migration guide: https://tomcat.apache.org/migration-10.1.html
- Tomcat 11.0 migration guide: https://tomcat.apache.org/migration-11.0.html
- Tomcat 11.0 SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html
- Tomcat 11.0 APR/Native guide: https://tomcat.apache.org/tomcat-11.0-doc/apr.html
- Tomcat 10.1 APR/Native guide: https://tomcat.apache.org/tomcat-10.1-doc/apr.html
