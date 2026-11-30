# Kiểm tra truststore của JVM và kho chứng chỉ hệ điều hành

> **Chương:** Mạng và TLS  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt kho chứng chỉ tin cậy của hệ điều hành với truststore mà JVM/JSSE sử dụng.
2. Xác định truststore thực tế của một tiến trình Java và thứ tự lựa chọn mặc định.
3. Kiểm tra certificate chain, SAN, hạn dùng và fingerprint trước khi thêm CA.
4. Tạo truststore riêng hoặc cập nhật truststore Java theo cách có thể kiểm soát và rollback.
5. Xử lý TLS trust cho Maven, Gradle, ứng dụng Java, CI runner, container và kết nối upstream của Nexus.
6. Chẩn đoán lỗi `PKIX path building failed`, `unable to find valid certification path` và các lỗi hostname/proxy khác.

## 1. Vì sao cần phân biệt hai trust store?

Khi client truy cập Nexus qua HTTPS, client cần xác minh certificate mà Nexus trình bày. Certificate thường được ký trực tiếp hoặc gián tiếp bởi một CA. Client phải có một trust anchor phù hợp và có thể xây dựng chain hợp lệ tới trust anchor đó.

Hệ điều hành và JVM có thể dùng các kho chứng chỉ khác nhau:

| Kho tin cậy | Ai thường sử dụng? | Ví dụ vị trí/cơ chế |
| --- | --- | --- |
| OS trust store | Công cụ hệ thống và ứng dụng native theo nền tảng | Windows Certificate Store, macOS Keychain, CA bundle trên Linux |
| JVM truststore | Java Secure Socket Extension (JSSE), TLS client/server chạy trong JVM | `cacerts`, `jssecacerts`, hoặc file được chỉ định bằng system property |

Việc cài CA vào Windows Certificate Store hoặc Linux CA bundle **không đảm bảo mọi JVM sẽ tự sử dụng CA đó**. Nhiều môi trường Java dùng truststore riêng trong Java runtime. Một số bản phân phối Java/OS có tích hợp hoặc đồng bộ CA hệ thống, nhưng hành vi phụ thuộc vendor, package và cấu hình; phải xác minh trên runtime thực tế.

Ví dụ thường gặp: `curl https://nexus.example.com` thành công nhưng `mvn dependency:resolve` báo PKIX. Hai tiến trình có thể đang đọc hai trust store khác nhau.

~~~mermaid
flowchart TD
    A["Client kết nối HTTPS tới Nexus"] --> B{"Client dùng runtime nào?"}
    B -->|Native tool| C["OS trust store / CA bundle"]
    B -->|Java process| D["JSSE trust manager"]
    D --> E["javax.net.ssl.trustStore nếu được đặt"]
    D --> F["jssecacerts nếu tồn tại"]
    D --> G["cacerts mặc định của Java"]
    C --> H["Xây dựng và kiểm tra certificate chain"]
    E --> H
    F --> H
    G --> H
    H --> I{"Chain + hostname + validity hợp lệ?"}
    I -->|Có| J["TLS handshake tiếp tục"]
    I -->|Không| K["TLS handshake thất bại"]
~~~

Sơ đồ biểu diễn cách chọn truststore phổ biến của JSSE; các ứng dụng có thể cài trust manager riêng hoặc dùng HTTP client có cấu hình TLS độc lập.

## 2. Truststore thực sự là gì?

Truststore là kho chứa certificate hoặc trust anchor mà ứng dụng dùng để xác minh peer trong TLS. Trong Java, trust manager đọc trust material để xác định certificate chain của server có được chấp nhận hay không.

Cần phân biệt:

- **Keystore:** thường chứa private key và certificate identity của chính ứng dụng/server, ví dụ certificate Nexus dùng để phục vụ HTTPS.
- **Truststore:** chứa CA/certificate mà ứng dụng tin cậy khi xác minh peer.
- **Certificate chain:** chuỗi certificate từ leaf/server certificate qua intermediate CA tới root CA (hoặc trust anchor được cấu hình).
- **CA bundle:** tập hợp nhiều certificate CA, thường được phân phối bởi OS hoặc nền tảng.

Một file JKS hoặc PKCS12 có thể được dùng làm keystore hoặc truststore tùy nội dung và cách cấu hình. Phân biệt theo mục đích và entries bên trong, không chỉ theo phần mở rộng file.

### 2.1. Trust anchor và chain

Trong mô hình TLS doanh nghiệp, Nexus có thể trình bày certificate được ký bởi intermediate CA nội bộ. JVM cần xây dựng đường tin cậy tới root/intermediate trust anchor có trong truststore. Nếu server không gửi intermediate certificate cần thiết, chain có thể không xây dựng được dù root CA đã được cài.

Trước khi import certificate, kiểm tra:

1. Hostname client truy cập có nằm trong Subject Alternative Name (SAN) của leaf certificate không.
2. Certificate còn hiệu lực tại thời điểm hiện tại không.
3. Issuer/subject và chain có đúng CA của tổ chức không.
4. Intermediate CA có được server gửi hoặc trust path có thể xây dựng không.
5. Fingerprint certificate/CA có khớp giá trị được quản trị viên cung cấp qua kênh độc lập không.

Không bỏ qua hostname verification để sửa lỗi SAN mismatch. Cài CA đúng cũng không sửa được certificate đã hết hạn hoặc SAN không khớp.

## 3. JVM chọn truststore mặc định như thế nào?

Trong JSSE, hành vi phổ biến của default trust manager như sau:

1. Nếu system property `javax.net.ssl.trustStore` được đặt, JSSE dùng file được chỉ định.
2. Nếu không đặt property, runtime kiểm tra `jssecacerts` trong thư mục security của Java.
3. Nếu không có `jssecacerts`, runtime thường dùng `cacerts` mặc định.

Vị trí thường gặp:

| Java runtime | Vị trí thường gặp |
| --- | --- |
| Linux/macOS JDK | `$JAVA_HOME/lib/security/cacerts` |
| Windows JDK | `%JAVA_HOME%\lib\security\cacerts` |
| Một số package/distribution | Có thể dùng symlink hoặc file được đồng bộ từ OS CA bundle |
| Custom runtime/container | Đường dẫn phụ thuộc image và cách build runtime |

Không hard-code một đường dẫn cho mọi vendor/version. Trước tiên xác định chính xác Java executable và `java.home` của tiến trình bị lỗi.

### 3.1. Xác định Java runtime đang chạy

Trên shell:

~~~bash
java -version
java -XshowSettings:properties -version 2>&1
~~~

Tìm các thuộc tính `java.home`, `java.vendor` và `java.version`. Với Maven/Gradle, so sánh:

~~~bash
mvn -version
gradle --version
~~~

Tool có thể chạy bằng JDK khác với `java` trên PATH do `JAVA_HOME`, wrapper, daemon, IDE hoặc CI agent. Kiểm tra chính tiến trình bị lỗi, không chỉ terminal tùy ý.

Trên Windows PowerShell:

~~~powershell
Get-Command java | Select-Object -ExpandProperty Source
$env:JAVA_HOME
java -XshowSettings:properties -version 2>&1 | Select-String 'java.home|java.vendor|java.version'
~~~

### 3.2. Kiểm tra property đang ghi đè

JVM có thể được khởi chạy với:

~~~text
-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Property có thể đến từ `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `MAVEN_OPTS`, `GRADLE_OPTS`, cấu hình service, IDE hoặc tham số khởi chạy container. Tìm trong cấu hình deployment/CI và environment của đúng tiến trình.

**Cảnh báo:** nếu `javax.net.ssl.trustStore` được đặt tới một đường dẫn không tồn tại hoặc file rỗng/sai định dạng, JSSE có thể không rơi về `cacerts` như người vận hành mong đợi. Kiểm tra path, quyền đọc, loại store và password.

## 4. OS trust store trên từng nền tảng

### 4.1. Windows

Windows có các certificate store như `Current User` và `Local Computer`, trong đó có vùng `Trusted Root Certification Authorities` và `Intermediate Certification Authorities`. Native applications có thể dùng Windows CryptoAPI/Schannel để tra cứu các store này.

Kiểm tra bằng PowerShell:

~~~powershell
Get-ChildItem Cert:\LocalMachine\Root | Select-Object Subject, Thumbprint, NotAfter
Get-ChildItem Cert:\CurrentUser\Root | Select-Object Subject, Thumbprint, NotAfter
~~~

JVM trên Windows không tự động có nghĩa là sẽ dùng toàn bộ Windows Root Store. Nếu cần tích hợp rõ ràng, phải cấu hình truststore Java hoặc cơ chế trust manager/provider được hỗ trợ, sau đó test Java client.

### 4.2. Linux

Linux distribution thường cung cấp CA bundle và lệnh cập nhật trust store. Ví dụ phổ biến:

~~~bash
# Debian/Ubuntu: cập nhật CA sau khi đặt certificate PEM đúng thư mục local CA
sudo update-ca-certificates

# RHEL-family: cập nhật trust anchors
sudo update-ca-trust
~~~

Đường dẫn và quy trình phụ thuộc distribution. Công cụ native như curl/OpenSSL thường dùng CA bundle hệ thống, nhưng Java có thể dùng `cacerts` riêng. Một số package Java trên Linux được đóng gói để liên kết/cập nhật truststore với OS CA; kiểm tra file thực tế và package owner.

### 4.3. macOS

macOS quản lý certificate trong Keychain, ví dụ System và login keychain. Native tooling có thể sử dụng Keychain trust policy. Không giả định một file `cacerts` của JDK bất kỳ tự đồng bộ với Keychain; kiểm tra vendor JDK và runtime.

## 5. Kiểm tra certificate của Nexus

Trước khi thay truststore, lấy certificate chain từ endpoint thực tế:

~~~bash
openssl s_client -connect nexus.example.com:443 -servername nexus.example.com -showcerts </dev/null
~~~

Lệnh trên giúp quan sát chain mà server trình bày. Kết quả `Verify return code` phụ thuộc CA store của OpenSSL trên máy chạy lệnh, không phải JVM truststore.

Kiểm tra certificate đã lưu thành file PEM:

~~~bash
openssl x509 -in nexus-server.pem -noout -subject -issuer -dates -fingerprint -sha256 -ext subjectAltName
~~~

Đối chiếu fingerprint SHA-256 với giá trị do đội PKI/Nexus cung cấp qua kênh tin cậy. Không tải certificate rồi tự tin nó chỉ vì endpoint đó đang bị lỗi trust.

### 5.1. Certificate chain và reverse proxy

Client thường kết nối tới hostname public của reverse proxy/load balancer. Vì vậy, certificate mà client xác minh là certificate proxy trình bày, không nhất thiết là certificate nội bộ của Nexus.

- Edge TLS: client cần trust CA ký certificate public endpoint.
- Proxy-to-Nexus TLS: reverse proxy cần trust certificate upstream của Nexus nếu đoạn này cũng dùng HTTPS.
- Nexus-to-upstream TLS: chính JVM/Nexus process cần trust CA của remote storage/upstream server.

Kiểm tra từng hop. Cài CA vào truststore của Maven client không sửa được lỗi Nexus proxy kết nối tới upstream; lỗi đó cần được xử lý trong trust configuration của Nexus server.

## 6. Kiểm tra JVM truststore bằng keytool

`keytool` đi cùng JDK/JRE và có thể liệt kê entries trong keystore/truststore.

Liệt kê truststore mặc định:

~~~bash
keytool -list -cacerts
~~~

Hoặc chỉ rõ file:

~~~bash
keytool -list -keystore "$JAVA_HOME/lib/security/cacerts"
~~~

Tool có thể hỏi password. Không đưa password thật vào command history hoặc script dùng chung. Một số JDK dùng password mặc định cho `cacerts`, nhưng không nên dựa vào điều đó; dùng cách truy cập được tổ chức phê duyệt.

Kiểm tra một alias cụ thể:

~~~bash
keytool -list -cacerts -alias company-root-ca
~~~

Để tránh nhầm JDK, gọi `keytool` từ cùng `JAVA_HOME` với tiến trình:

~~~bash
"$JAVA_HOME/bin/keytool" -list -cacerts
~~~

Trên Windows, dùng `$env:JAVA_HOME\bin\keytool.exe` tương ứng.

## 7. Cập nhật truststore an toàn

Có hai cách chính: cập nhật `cacerts` của runtime hoặc tạo truststore riêng. Với workload cần tách biệt, truststore riêng thường dễ kiểm soát và rollback hơn.

### 7.1. Lấy CA qua kênh tin cậy

Nhận certificate CA từ PKI/security team hoặc nguồn phân phối được quản trị. Xác minh fingerprint/subject/issuer và thời hạn trước khi import. Ưu tiên import **CA certificate cần thiết** thay vì pin leaf certificate ngắn hạn, trừ khi kiến trúc chủ động dùng certificate pinning.

Không import một certificate không rõ nguồn gốc vào `cacerts` dùng chung của máy hoặc base image.

### 7.2. Tạo truststore riêng

Ví dụ tạo PKCS12 truststore mới:

~~~bash
keytool -importcert \
  -alias company-root-ca \
  -file company-root-ca.pem \
  -keystore nexus-truststore.p12 \
  -storetype PKCS12
~~~

Xác nhận fingerprint khi keytool hiển thị prompt trước khi chấp nhận. Sau đó liệt kê lại:

~~~bash
keytool -list -keystore nexus-truststore.p12 -storetype PKCS12
~~~

Đặt truststore ở vị trí chỉ user chạy ứng dụng có quyền đọc. Hạn chế quyền ghi để tiến trình không tin cậy không thể thêm CA. Password truststore bảo vệ thao tác quản trị store; nó không thay thế kiểm soát filesystem và không phải secret dùng để mã hóa certificate public.

### 7.3. Cấu hình JVM dùng truststore riêng

Khởi chạy Java với:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar application.jar
~~~

Nếu truststore có password riêng, cấu hình `javax.net.ssl.trustStorePassword` qua secret/configuration mechanism được bảo vệ, không ghi literal vào repository hoặc shell history. Một số framework/client có trust manager hoặc SSLContext riêng, nên system property không nhất thiết điều khiển mọi kết nối.

### 7.4. Cập nhật cacerts mặc định

Nếu tổ chức quyết định cập nhật truststore mặc định, sao lưu file trước, xác định đúng Java home và dùng `keytool` đi cùng runtime đó:

~~~bash
cp "$JAVA_HOME/lib/security/cacerts" "$JAVA_HOME/lib/security/cacerts.backup"
"$JAVA_HOME/bin/keytool" -importcert \
  -alias company-root-ca \
  -file company-root-ca.pem \
  -cacerts
~~~

Thao tác có thể cần quyền administrator/root. Trên package-managed JDK, cập nhật file trực tiếp có thể bị package update ghi đè hoặc tạo drift; ưu tiên cơ chế CA của package/distribution hoặc truststore riêng theo tiêu chuẩn nền tảng.

## 8. Maven, Gradle và ứng dụng Java

### 8.1. Maven

Maven chạy trong JVM. Nếu Maven gọi Nexus qua HTTPS bằng Java HTTP/TLS stack mặc định, truststore JVM của Maven cần tin CA phù hợp.

Kiểm tra Maven runtime:

~~~bash
mvn -version
~~~

Cấu hình tạm cho một lần chạy có thể dùng `MAVEN_OPTS` hoặc JVM options đã được tổ chức chuẩn hóa:

~~~bash
export MAVEN_OPTS="-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12"
mvn -U dependency:resolve
~~~

Không nhầm `settings.xml` server credentials với TLS trust. Username/password trong Maven settings xác thực repository; truststore dùng để xác minh certificate HTTPS.

### 8.2. Gradle

Gradle daemon chạy trong một JVM, có thể giữ process lâu sau khi environment thay đổi. Cấu hình JVM arguments qua `org.gradle.jvmargs` trong `gradle.properties` hoặc cơ chế runner được quản lý:

~~~properties
org.gradle.jvmargs=-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
~~~

Không commit password truststore vào `gradle.properties`. Sau khi thay trust configuration, dừng daemon cũ trong môi trường kiểm soát để lần chạy tiếp theo dùng JVM mới:

~~~bash
gradle --stop
gradle dependencies
~~~

### 8.3. Java application và HTTP clients

Ứng dụng có thể dùng JSSE default trust manager hoặc tự tạo SSLContext/trust manager. Framework, SDK hoặc HTTP client có thể cho phép custom truststore riêng. Nếu system property đã đúng nhưng một client vẫn fail, kiểm tra cấu hình TLS của thư viện đó và xem ứng dụng có cài trust manager riêng không.

Không dùng trust-all `TrustManager`, hostname verifier chấp nhận mọi host hoặc tắt xác minh certificate để vượt qua lỗi. Các workaround đó bỏ kiểm soát danh tính server và tạo nguy cơ man-in-the-middle.

## 9. CI runner và container image

### 9.1. CI runner

Đảm bảo lệnh build dùng đúng JDK đã được cài CA. Trong pipeline, ghi lại `java -version`, `mvn -version` hoặc `gradle --version`; không in secret. Cùng một runner có thể có nhiều JDK và mỗi JDK có truststore khác nhau.

Thiết kế tốt:
- Base runner/JDK image được quản lý và cập nhật CA theo quy trình.
- Custom truststore được mount read-only hoặc tạo từ secret/config đã kiểm tra.
- Build/test job và publisher job dùng trust policy nhất quán.
- Cache không che lỗi TLS của lần tải mới; test bằng cache sạch khi nghiệm thu.
- Fingerprint, alias và version CA được ghi vào change record.

### 9.2. Container

Container có filesystem và runtime riêng. Cài CA trên host không tự thêm CA vào container. Một image có thể chứa OS CA bundle và JVM `cacerts` độc lập.

Ví dụ Dockerfile minh họa cho Debian-based JDK image:

~~~dockerfile
FROM eclipse-temurin:21-jdk
COPY company-root-ca.crt /usr/local/share/ca-certificates/company-root-ca.crt
RUN update-ca-certificates
RUN keytool -importcert -noprompt -trustcacerts \
    -alias company-root-ca \
    -file /usr/local/share/ca-certificates/company-root-ca.crt \
    -cacerts
~~~

Đây là ví dụ cho image Debian-based; command và path khác trên Alpine, distroless hoặc image vendor khác. Trong production, xác minh base image, fingerprint CA, JDK path và build provenance. Nếu dùng custom truststore, mount/copy file theo chính sách secret/config thay vì sửa `cacerts` không kiểm soát.

## 10. Nexus server kết nối upstream HTTPS

Ngoài client kết nối tới Nexus, Nexus Repository còn có thể đóng vai trò client khi truy cập remote storage của proxy repository, ví dụ Maven Central, npm registry hoặc PyPI. TLS trust lúc này nằm ở phía **Nexus server runtime**.

Nếu proxy repository báo lỗi remote certificate:

1. Xác định hostname remote storage và certificate chain mà Nexus server nhận.
2. Kiểm tra thời gian hệ thống, DNS, proxy egress và TLS interception.
3. Xác minh CA/fingerprint với upstream hoặc security team.
4. Cấu hình trust theo cơ chế/version của Nexus Repository được tổ chức hỗ trợ.
5. Restart/reload chỉ theo quy trình vận hành của Nexus; xác nhận các proxy request sau thay đổi.

Không mặc định import CA vào JDK trên laptop developer sẽ sửa lỗi Nexus proxy. Cũng không chỉnh trực tiếp truststore bên trong installation mà bỏ qua backup/upgrade process; Nexus version/edition có thể quản lý trust configuration riêng hoặc yêu cầu quy trình restart.

## 11. Chẩn đoán lỗi TLS

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `PKIX path building failed` | JVM không xây được chain tới trust anchor | Xác định truststore thực tế, kiểm tra root/intermediate chain |
| `unable to find valid certification path` | CA thiếu hoặc store JVM khác OS store | So sánh `java.home`, truststore property và `keytool -list` |
| `No subject alternative DNS name matching` | Hostname không nằm trong SAN | Dùng hostname đúng hoặc cấp certificate đúng SAN |
| `CertificateExpiredException` | Leaf/intermediate/root hết hạn | Kiểm tra dates và chain; renew certificate |
| `UntrustedCertificateException` hoặc lỗi tương đương | Trust anchor không được tin | Xác minh issuer/fingerprint và CA distribution |
| `handshake_failure` | Cipher/protocol/client certificate/SNI hoặc TLS policy | Kiểm tra TLS version, cipher, mTLS, SNI và proxy log |
| curl thành công, Maven lỗi | OS CA bundle và JVM truststore khác | So OS tooling với JVM/Maven runtime thực tế |
| Host trust được, container lỗi | Container thiếu CA hoặc JDK khác | Kiểm tra trong container và runtime image |
| Chỉ một Gradle build lỗi sau CA update | Gradle daemon cũ hoặc custom SSLContext | Dừng daemon, kiểm tra JVM args và client config |
| Nexus proxy lỗi upstream | Truststore phía Nexus server hoặc TLS interception | Kiểm tra remote host từ Nexus và server logs |

### 11.1. Bật JSSE debug có kiểm soát

Trong lab hoặc một lần tái hiện ngắn, có thể bật:

~~~bash
JAVA_TOOL_OPTIONS="-Djavax.net.debug=ssl,handshake,trustmanager" mvn -U dependency:resolve
~~~

Log có thể rất dài và chứa hostname, certificate details hoặc thông tin môi trường. Chỉ bật tạm thời, giới hạn phạm vi, lưu vào nơi được kiểm soát và tắt sau khi điều tra. Không bật debug TLS toàn cluster trong thời gian dài.

### 11.2. Trình tự điều tra

1. Ghi hostname/port, client, Java vendor/version, thời điểm và lỗi đầy đủ.
2. Xác định tiến trình chạy bằng JDK nào; xem `mvn -version`/`gradle --version`/`java.home`.
3. Kiểm tra `javax.net.ssl.trustStore`, `trustStoreType` và các environment/JVM options.
4. Liệt kê truststore thực bằng keytool; xác định alias và CA có mặt.
5. Lấy chain từ đúng endpoint với SNI; kiểm tra SAN, issuer, dates và intermediate.
6. Đối chiếu fingerprint qua kênh tin cậy; không import certificate không xác minh.
7. Test lại từ cùng runtime/container với cache sạch.
8. Nếu Nexus gọi upstream, điều tra riêng trên Nexus server và remote storage.

Không sửa lỗi bằng `curl -k`, `-Dcom.sun.net.ssl.checkRevocation=false`, trust-all manager hay hostname verifier bỏ qua kiểm tra. Các tùy chọn này làm mất một phần hoặc toàn bộ xác minh cần thiết.

## 12. Rotation CA và quản trị vòng đời trust

CA, intermediate và leaf certificate đều có vòng đời. Kế hoạch rotation cần tính đến thời gian overlap giữa chain cũ và mới.

1. Nhận CA/intermediate mới và xác minh fingerprint qua PKI team.
2. Thêm trust anchor mới vào các JVM/OS trust stores liên quan trước khi server chuyển certificate.
3. Test từ developer workstation, CI runner, container và Nexus server nếu các phía đều kết nối qua TLS.
4. Cập nhật certificate trên Nexus/reverse proxy/upstream theo change window.
5. Theo dõi handshake và lỗi PKIX/SAN sau cutover.
6. Gỡ CA cũ sau khi không còn endpoint/consumer hợp lệ dùng chain cũ.
7. Lưu inventory alias, fingerprint, owner, expiry và runtime scope.

Không xóa CA cũ quá sớm nếu còn consumer chưa được cập nhật. Ngược lại, để trust anchors lỗi thời không kiểm soát làm tăng bề mặt tin cậy. Đánh giá phạm vi ảnh hưởng và rollback trước từng lần rotation.

## 13. Bài thực hành: sửa lỗi truststore trong CI

**Bối cảnh:** Một pipeline Maven tải dependency từ Nexus HTTPS. Trên laptop, `curl` truy cập thành công; CI runner báo `PKIX path building failed`. Nexus sử dụng certificate do CA nội bộ ký.

### Nhiệm vụ A — xác định truststore
1. Ghi `java -version`, `mvn -version` và `java.home` trong runner.
2. Kiểm tra `JAVA_HOME`, `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS` và property `javax.net.ssl.trustStore`.
3. Dùng `keytool -list -cacerts` với đúng JDK của Maven.
4. Dùng `openssl s_client` để lấy certificate chain từ hostname Nexus với SNI.
5. So sánh kết quả với OS trust store và ghi nhận CA/intermediate còn thiếu.

### Nhiệm vụ B — tạo truststore riêng
1. Nhận root/intermediate CA từ PKI team.
2. Xác minh SHA-256 fingerprint qua kênh độc lập.
3. Tạo `nexus-truststore.p12` bằng keytool.
4. Cấp quyền file read-only phù hợp cho runner.
5. Cấu hình JVM Maven dùng truststore riêng.

### Nhiệm vụ C — xác minh
1. Chạy restore từ cùng runner và JDK.
2. Dùng workspace/cache sạch để chứng minh request TLS mới.
3. Xác nhận không có trust-all hoặc tắt hostname verification.
4. Thử hostname không khớp trong lab để bảo đảm kiểm tra SAN vẫn hoạt động.
5. Ghi alias, fingerprint, JDK version, truststore path và kết quả.

### Nhiệm vụ D — kiểm tra container và server-side
1. Chạy cùng test trong container build.
2. Kiểm tra host CA bundle không bị nhầm với JVM truststore.
3. Nếu Nexus proxy báo lỗi khi truy cập upstream, kiểm tra trust trên Nexus server riêng.
4. Thử rotation CA trong lab với overlap và rollback.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Client | Maven/Gradle/application và version |
| Java runtime | Vendor, version, `java.home` |
| OS/container | Distribution và base image |
| Nexus endpoint | Hostname, port, reverse proxy nếu có |
| Certificate | Subject, SAN, issuer, validity |
| Trust anchor | Alias, SHA-256 fingerprint, owner |
| Truststore | OS/JVM, path, type và scope |
| JVM options | Property và nguồn cấu hình |
| Test | curl/native, keytool, Java client, clean cache |
| Result | TLS pass, hostname validation pass |
| Rotation | Expiry, owner, next review, rollback |

### Câu hỏi tự đánh giá
1. Vì sao `curl` thành công không chứng minh Maven JVM tin certificate?
2. OS trust store và JSSE truststore có thể khác nhau như thế nào?
3. JSSE thường tìm truststore theo thứ tự nào?
4. `javax.net.ssl.trustStore` có tác dụng gì?
5. Vì sao cần kiểm tra `java.home` của đúng tiến trình thay vì chỉ `JAVA_HOME` của terminal?
6. Keystore khác truststore ở mục đích nào?
7. Vì sao phải xác minh fingerprint CA qua kênh độc lập trước khi import?
8. Root CA có trong store nhưng handshake vẫn lỗi có thể do nguyên nhân nào?
9. Vì sao cài CA trên host không đảm bảo container có cùng trust?
10. TLS trust cho Nexus-to-upstream nằm ở phía nào?
11. Làm thế nào dùng JSSE debug mà không tạo log rủi ro?
12. Rotation CA cần overlap và rollback như thế nào?

## 14. Ghi nhớ

- **OS trust store và JVM truststore là hai phạm vi tin cậy có thể khác nhau.** Thành công của curl/native client không chứng minh Java client thành công.
- Xác định đúng Java vendor/version, `java.home`, JVM options và truststore thực tế của tiến trình.
- JSSE thường dùng `javax.net.ssl.trustStore` nếu được đặt; nếu không, kiểm tra `jssecacerts` rồi `cacerts` trong runtime.
- Phân biệt keystore, truststore, CA bundle, trust anchor và certificate chain.
- Trước khi import CA, xác minh subject/issuer, SAN, validity, chain và SHA-256 fingerprint qua kênh tin cậy.
- Ưu tiên truststore riêng khi cần kiểm soát theo workload; nếu sửa `cacerts`, backup đúng runtime và đánh giá package/upgrade impact.
- Kiểm tra riêng developer machine, CI runner, container, reverse proxy và Nexus server-to-upstream; mỗi hop có thể dùng trust configuration khác.
- Không tắt certificate/hostname verification để vượt lỗi. Dùng log TLS có kiểm soát, rotation plan và rollback để vận hành an toàn.

## Tài liệu tham khảo

- [Oracle Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Oracle keytool Command Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)
- [OpenJDK — Security Developer Guide](https://docs.oracle.com/en/java/javase/21/security/)
- [Mozilla CA Certificate Program](https://www.mozilla.org/en-US/about/governance/policies/security-group/certs/)
- [Sonatype — Nexus Repository Documentation](https://help.sonatype.com/en/)
