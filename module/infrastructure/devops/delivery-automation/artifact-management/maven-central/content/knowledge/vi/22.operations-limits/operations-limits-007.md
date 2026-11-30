# Chẩn đoán sự cố mạng, TLS, proxy và định tuyến kho

Khi Maven hoặc Gradle không tải được dependency từ Maven Central, nguyên nhân có thể nằm ở DNS, firewall, proxy, TLS, URL repository hoặc repository manager. Thông báo lỗi thường xuất hiện trong build tool, nhưng cần kiểm tra theo từng lớp trước khi thay đổi POM hoặc dependency.

Cách chẩn đoán hiệu quả là dùng cùng một artifact URL để so sánh kết quả giữa curl, Java/Maven và Gradle. Nếu curl tải được nhưng Maven báo PKIX path building failed, hãy xem truststore của JDK chạy Maven. Nếu cả curl và build tool đều timeout, hãy kiểm tra DNS, route, firewall hoặc proxy trước.

Bài học thuộc chương **Vận hành và hạn mức** trong quy trình sử dụng và xuất bản thư viện JVM lên Maven Central. Sau bài học, bạn có thể:

- Phân lớp sự cố theo DNS, TCP, proxy, TLS, HTTP và repository resolver.
- Kiểm tra kết nối bằng PowerShell, cURL và OpenSSL.
- Cấu hình proxy cho Maven và Gradle.
- Phân biệt truststore của JDK với kho chứng chỉ của trình duyệt hoặc hệ điều hành.
- Kiểm tra mirror, repository manager và URL canonical.
- Phân biệt các mã 403, 407, 429, 404 và 5xx.
- Thu thập bằng chứng cho đội network/platform mà không làm lộ credentials.
## 1. Mô hình kết nối theo từng lớp

~~~mermaid
flowchart TD
    A["Maven / Gradle cần artifact"] --> B["Chọn repository và mirror"]
    B --> C["Resolve hostname qua DNS"]
    C --> D["Mở TCP tới proxy hoặc host đích:443"]
    D --> E["Proxy CONNECT nếu có"]
    E --> F["TLS handshake và kiểm tra certificate"]
    F --> G["Gửi HTTPS request"]
    G --> H["CDN / repository manager trả HTTP"]
    H --> I["Resolver tải POM, metadata và JAR"]
~~~

| Lớp | Câu hỏi cần trả lời | Dấu hiệu lỗi |
| --- | --- | --- |
| Repository routing | Build tool đang gọi URL nào? | Sai host/path, request đi nhầm repository |
| DNS | Hostname có phân giải được không? | UnknownHostException, Could not resolve host |
| TCP/network | Có mở được kết nối port 443 không? | Timeout, connection refused, reset |
| Proxy | Proxy có cho CONNECT và xác thực không? | 407 Proxy Authentication Required |
| TLS | Certificate chain, hostname và thời hạn có hợp lệ không? | PKIX path building failed, SSLHandshakeException |
| HTTP/CDN | Server trả mã nào và body nói gì? | 403, 404, 429, 5xx |
| Artifact resolution | File có đúng GAV/path không? | POM/JAR không tìm thấy, checksum mismatch |

Một lỗi ở lớp HTTP thường có nghĩa DNS, TCP và TLS đã hoạt động đủ để server trả response. Khi đó, hãy kiểm tra URL, GAV và mirror trước khi yêu cầu mở firewall.

## 2. Phân biệt endpoint tiêu thụ và xuất bản

| Mục đích | Hostname/URL | Ghi chú |
| --- | --- | --- |
| Tải dependency | https://repo.maven.apache.org/maven2/ | Endpoint mặc định phổ biến |
| Tải dependency | https://repo1.maven.org/maven2/ | Endpoint TLS chính thức khác |
| Publisher Portal | https://central.sonatype.com/ | Portal và Publisher API |
| Kiểm tra dịch vụ | https://status.maven.org/ | Trang trạng thái Central Repository |

Sonatype xác nhận chỉ repo1.maven.org và repo.maven.apache.org được hỗ trợ cho TLS của Central. Hostname legacy như central.maven.org không phải endpoint TLS hợp lệ; dùng chúng qua HTTPS có thể dẫn tới cảnh báo certificate hoặc HTTP 403. Nếu response nói 403 Use https://repo1.maven.org, hãy kiểm tra URL trong POM, settings.xml và cấu hình upstream của repository manager.

Không dùng central.sonatype.com làm Maven repository để tải dependency thông thường. Đây là host của Publisher Portal/API. Không dùng endpoint repository consumer làm URL upload.

Nguồn: [Sonatype Central — SSL Endpoints](https://central.sonatype.org/faq/ssl/) và [Central Status](https://central.sonatype.org/central-status/).

## 3. Kiểm tra DNS và TCP

### Windows PowerShell

~~~powershell
Resolve-DnsName repo.maven.apache.org
Resolve-DnsName repo1.maven.org
Test-NetConnection repo.maven.apache.org -Port 443
Test-NetConnection repo1.maven.org -Port 443
~~~

Nếu Resolve-DnsName không có sẵn, dùng nslookup. Trường TcpTestSucceeded phải là True nếu kết nối TCP trực tiếp được phép. Nếu tổ chức bắt buộc đi qua proxy, kết quả TCP trực tiếp tới Central có thể thất bại trong khi request qua proxy vẫn hoạt động.

### Linux/macOS

~~~bash
getent hosts repo.maven.apache.org
getent hosts repo1.maven.org
nc -vz repo.maven.apache.org 443
nc -vz repo1.maven.org 443
~~~

Nếu không có getent, dùng nslookup hoặc dig. Nếu TCP timeout, cung cấp hostname, port và thời điểm cho network team để kiểm tra DNS resolver, outbound firewall, NAT, VPN hoặc route.

Không hard-code IP trả về từ một lần phân giải DNS; Central dùng hạ tầng CDN nên địa chỉ có thể thay đổi. Luồng tiêu thụ thông thường cần outbound HTTPS, không cần mở inbound port từ Internet vào máy build.

## 4. Kiểm tra HTTPS bằng cURL

Dùng một POM đã biết tồn tại để kiểm tra:

~~~bash
curl -Ivs --connect-timeout 10 --max-time 30 \
  https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

Trong Windows PowerShell, gọi curl.exe để tránh nhầm với alias Invoke-WebRequest:

~~~powershell
curl.exe -Ivs --connect-timeout 10 --max-time 30 https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

Đọc kết quả theo thứ tự:

1. Could not resolve host: DNS chưa phân giải được.
2. Trying ... rồi timeout: kiểm tra route, firewall, proxy hoặc CDN.
3. Connected to ... nhưng lỗi TLS: xem certificate chain, hostname, thời gian hệ thống và truststore.
4. HTTP 407: proxy yêu cầu xác thực hoặc credentials proxy không đúng.
5. HTTP 403 hoặc 429: đọc response body/headers để phân biệt endpoint sai, policy block và rate limit.
6. HTTP 200: đường đi cURL hoạt động; vẫn cần kiểm tra JDK truststore và cấu hình Maven/Gradle riêng.

curl và Java có thể dùng kho CA khác nhau. Một request thành công từ trình duyệt hoặc cURL không chứng minh JDK đang chạy Maven/Gradle cũng tin cậy certificate đó.

Không đưa output verbose chưa rà soát vào ticket công khai. Proxy có thể thêm header hoặc thông tin định danh; hãy loại bỏ username, token, cookie và địa chỉ nội bộ trước khi chia sẻ.
## 5. Kiểm tra proxy doanh nghiệp

Proxy có thể nằm giữa máy build và Internet. Một proxy HTTP thường tạo tunnel CONNECT host:443 để client thiết lập TLS tới repository. Nếu proxy yêu cầu xác thực, nó có thể trả 407 Proxy Authentication Required trước khi TLS tới Central bắt đầu.

Hỏi network team các thông tin cần thiết:

- Hostname và port proxy.
- Proxy protocol mà client cần khai báo.
- Proxy có yêu cầu username/password, NTLM hoặc xác thực tích hợp không.
- Hostname nào phải nằm trong nonProxyHosts.
- Proxy có TLS inspection hay không; nếu có, CA gốc nào do tổ chức cấp.
- Outbound egress IP nào được sử dụng bởi máy developer, runner và repository manager.

Không suy đoán protocol từ URL đích. Trong cấu hình Maven, protocol http thường mô tả giao thức kết nối tới proxy HTTP; request HTTPS tới Central vẫn được tunnel qua proxy bằng CONNECT.

## 6. Cấu hình proxy cho Maven

Maven lấy proxy từ settings.xml. User settings thường nằm ở:

~~~text
${user.home}/.m2/settings.xml
~~~

Ví dụ cấu hình proxy HTTP có xác thực:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>corporate-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.net</host>
      <port>8080</port>
      <username>PROXY_USERNAME</username>
      <password>PROXY_PASSWORD_FROM_SECRET_STORE</password>
      <nonProxyHosts>localhost|127.0.0.1|*.internal.example</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
~~~

Thay host, port và danh sách nonProxyHosts bằng cấu hình do network team cấp. Không commit username/password thật vào repository; giữ settings.xml trong user home với quyền truy cập phù hợp hoặc để CI render từ secret manager.

nonProxyHosts là danh sách hostname không đi qua proxy; Maven dùng ký tự | để phân tách pattern. Chỉ thêm domain nội bộ thật sự cần bypass. Nếu đặt repo.maven.apache.org vào đây trong môi trường chỉ được phép ra Internet qua proxy, request sẽ đi trực tiếp và có thể bị firewall chặn.

Maven hỗ trợ nhiều proxy entry nhưng chỉ một proxy phù hợp protocol được chọn theo cấu hình hoạt động. Đừng để nhiều proxy cùng active mà không hiểu thứ tự và cách Maven chọn proxy.

Nguồn: [Apache Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html) và [Settings Reference](https://maven.apache.org/settings.html).

## 7. Cấu hình proxy cho Gradle

Gradle dùng các JVM system properties tiêu chuẩn để cấu hình proxy. Các giá trị có thể đặt trong gradle.properties.

Ví dụ cho HTTPS proxy:

~~~properties
systemProp.https.proxyHost=proxy.example.net
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.0.0.1|*.internal.example
~~~

Nếu proxy yêu cầu xác thực, Gradle hỗ trợ các thuộc tính tương ứng:

~~~properties
systemProp.https.proxyUser=PROXY_USERNAME
systemProp.https.proxyPassword=PROXY_PASSWORD_FROM_SECRET_STORE
~~~

Nên đặt credentials trong user-level gradle.properties thuộc GRADLE_USER_HOME hoặc cấp qua secret manager trong CI; không commit password vào gradle.properties của project. Gradle có thuộc tính riêng cho HTTP và HTTPS; thuộc tính bypass vẫn có tên http.nonProxyHosts kể cả khi cấu hình HTTPS proxy.

Kiểm tra Gradle đang chạy bằng JVM nào:

~~~bash
./gradlew --version
~~~

Nếu wrapper distribution cũng không tải được, proxy có thể cần được cấu hình cho chính Gradle Wrapper. Wrapper tải Gradle distribution trước khi build script và repository block được thực thi.

Nguồn: [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html) và [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html).

## 8. Chẩn đoán TLS và certificate chain

TLS handshake xác minh server bằng certificate chain và hostname. Lỗi certificate thường xảy ra khi Java không tin cậy CA phát hành certificate, certificate hết hạn/chưa có hiệu lực, hostname không khớp hoặc proxy thay certificate mà JDK không tin cậy CA gốc.

| Thông báo | Ý nghĩa thường gặp |
| --- | --- |
| PKIX path building failed | Java không xây dựng được chain tới CA được tin cậy |
| unable to find valid certification path | Truststore không có CA phù hợp hoặc chain không đầy đủ |
| CertificateExpiredException | Certificate hết hạn hoặc đồng hồ máy sai |
| No subject alternative DNS name matching | Hostname trong URL không khớp SAN của certificate |
| SSLHandshakeException | Handshake TLS thất bại; cần đọc cause và certificate details |

Trên Linux/macOS, nếu đã cài OpenSSL:

~~~bash
openssl s_client \
  -connect repo.maven.apache.org:443 \
  -servername repo.maven.apache.org \
  -showcerts </dev/null
~~~

Tham số -servername truyền SNI để server/CDN chọn certificate đúng hostname. Trên Windows, có thể dùng keytool của JDK để xem certificate server:

~~~powershell
keytool -printcert -sslserver repo.maven.apache.org:443 -rfc
~~~

Đối chiếu Subject, Issuer, SAN và thời hạn. Nếu Issuer là CA doanh nghiệp thay vì public CA, có thể đang có TLS inspection. Xác minh với network/security team rằng đây là proxy chính thức và lấy CA root từ kênh được quản lý.

### Xác định JDK và truststore Maven/Gradle thực sự dùng

~~~bash
mvn -v
./gradlew --version
java -XshowSettings:properties -version
~~~

mvn -v và ./gradlew --version hiển thị Java runtime của từng build tool. Có thể Maven và Gradle đang dùng hai JDK khác nhau.

JSSE ưu tiên truststore được chỉ định bằng javax.net.ssl.trustStore. Nếu không chỉ định, Java tìm jssecacerts rồi cacerts trong JDK đang chạy. Một truststore tùy chỉnh không có public root CA có thể làm kết nối tới Central thất bại ngay cả khi đã thêm CA doanh nghiệp.

Nếu tổ chức dùng TLS inspection, chỉ cài CA root do security team cấp và xác minh fingerprint qua kênh độc lập. Dùng truststore được quản lý, có cả các public CA cần thiết và corporate CA hợp lệ. Không import certificate leaf lấy tùy tiện từ một kết nối lỗi.

Có thể chỉ định truststore qua -Djavax.net.ssl.trustStore và -Djavax.net.ssl.trustStoreType. Với Maven, JVM options thường được đặt qua MAVEN_OPTS hoặc file cấu hình JVM của Maven; với Gradle, có thể dùng systemProp.javax.net.ssl.trustStore trong gradle.properties. Bảo vệ truststore và password; không truyền password nhạy cảm trực tiếp trên command line hoặc commit vào Git.

### Bật TLS debug khi cần

~~~bash
MAVEN_OPTS="-Djavax.net.debug=ssl,handshake,trustmanager" mvn -U -e -X dependency:resolve
~~~

Với Gradle:

~~~bash
./gradlew --no-daemon -Djavax.net.debug=ssl,handshake,trustmanager --info dependencies
~~~

Debug có thể tạo lượng log lớn và chứa thông tin về môi trường/kết nối. Chỉ bật trong lần tái hiện có kiểm soát, lưu log trong vùng hạn chế truy cập và redact trước khi chia sẻ.

Nguồn: [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html).
## 9. Kiểm tra mirror và định tuyến repository trong Maven

Maven có thể không truy cập URL ghi trong POM vì settings.xml khai báo mirror thay thế. Xem cấu hình hiệu lực:

~~~bash
mvn help:effective-settings
mvn help:effective-pom
~~~

Hai lệnh có thể hiển thị thông tin cấu hình nhạy cảm hoặc URL nội bộ. Không đăng nguyên output lên issue công khai; hãy redact trước khi chia sẻ.

Kiểm tra:

- mirrors và mirrorOf: repository nào bị thay bằng mirror.
- proxies: proxy có active và đúng host/port không.
- profiles và activeProfiles: repository profile nào được kích hoạt.
- repositories và pluginRepositories: dependency và Maven plugin có thể dùng repository khác nhau.
- server: ID credentials có khớp ID mirror/repository yêu cầu xác thực không.

Ví dụ mirror Central qua repository manager nội bộ:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven-proxy</id>
      <name>Company Maven Repository Manager</name>
      <url>https://repo.example.net/repository/maven-public/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
~~~

Nếu tổ chức muốn mọi repository đi qua repository manager, có thể dùng mirrorOf *, nhưng chỉ khi manager được cấu hình proxy/host các repository cần thiết. Một mirror toàn cục có thể khiến repository riêng của dự án hoặc plugin không truy cập được nếu manager không proxy chúng.

Maven chọn một mirror phù hợp cho repository; không khai báo nhiều mirror với kỳ vọng chúng tự động failover theo thứ tự. Mirror ID cũng ảnh hưởng đến việc Maven chọn credentials từ servers.

Nguồn: [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html) và [Settings Reference](https://maven.apache.org/settings.html).

## 10. Kiểm tra định tuyến repository trong Gradle

Gradle khai báo repository theo phạm vi build. Một project có thể có repository dependency trong repositories, repository plugin trong pluginManagement.repositories hoặc pluginManagement block. Kiểm tra cả hai luồng vì plugin có thể tải thất bại trước khi dependency project được resolve.

Ví dụ repository Central trực tiếp:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

Ví dụ repository manager nội bộ:

~~~kotlin
repositories {
    maven {
        name = "companyMavenProxy"
        url = uri("https://repo.example.net/repository/maven-public/")
    }
}
~~~

Khi chẩn đoán, kiểm tra:

- settings.gradle(.kts) và pluginManagement.repositories.
- dependencyResolutionManagement.repositories nếu build dùng centralized repository declarations.
- repositories trong project/subproject.
- content filters, exclusive content và repository order.
- Gradle init scripts trong GRADLE_USER_HOME/init.d có thể thêm hoặc thay repository.
- Proxy JVM properties và JDK mà Gradle daemon sử dụng.

Chạy --info để xem repository request và cache behavior; dùng --stacktrace để xem nguyên nhân exception. Không dùng --refresh-dependencies như bước đầu tiên cho mọi lỗi mạng: nó buộc resolver kiểm tra lại metadata/artifact và có thể tạo thêm traffic khi Central hoặc proxy đang rate limit.

## 11. Repository manager, cache và định tuyến outbound

Nexus Repository Manager hoặc JFrog Artifactory có thể làm proxy/cache cho Maven Central. Mô hình này giúp developer và CI lấy cùng artifact từ một điểm trong mạng, giảm request lặp ra Internet và tạo nơi tập trung kiểm soát egress.

Một cấu hình vận hành tốt cần:

- Remote repository trỏ tới một endpoint TLS canonical của Central.
- Cache hoạt động và không bị bypass bởi các job/tool khác.
- Virtual/group repository bao gồm remote cần thiết cho build.
- Quy tắc timeout/retry hợp lý; không retry liên tục khi upstream trả lỗi.
- Log outbound request có thể truy vết client/job mà không ghi secret.
- Quản lý allowlist host/port ở firewall theo hostname và chính sách DNS/CDN.
- Theo dõi dung lượng cache, lỗi upstream và tỷ lệ cache hit.

Không mirror toàn bộ Central bằng cách crawl hoặc tải toàn bộ repository. Chỉ proxy/cache các artifact thực sự cần cho build và runtime theo điều khoản sử dụng. Nếu dùng repository manager nhưng vẫn nhận 429, kiểm tra công cụ nào đang bypass manager: container build, SCA scanner, SBOM generator, CI job, plugin hoặc máy developer.

Sonatype hiện áp dụng consumption limits cho traffic có volume cao. 429 Too Many Requests thường phản ánh lưu lượng tổng hợp qua tổ chức, NAT, VPN, CI provider, repository manager hoặc công cụ tự động; không nhất thiết chỉ build vừa thất bại gây ra. Biện pháp phù hợp là giảm request không cần thiết, dùng cache, gom truy cập qua repository manager và sửa job tải lặp. Retry dồn dập hoặc đổi IP để né limit có thể làm tình hình nghiêm trọng hơn.

Nguồn: [Sonatype Central — 429 Too Many Requests](https://central.sonatype.org/faq/429-error/) và [Central Status](https://central.sonatype.org/central-status/).

## 12. Đọc mã HTTP và triệu chứng phổ biến

Không kết luận nguyên nhân chỉ từ một mã HTTP. Đọc response body, hostname, request path và thời điểm để xác định response đến từ proxy, repository manager hay Central.

| Dấu hiệu | Nguyên nhân có thể | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| UnknownHostException | DNS không phân giải được hostname | Resolve-DnsName, nslookup, kiểm tra DNS nội bộ |
| Connect timed out | Firewall, route, NAT, proxy hoặc CDN không phản hồi | Test-NetConnection, nc, curl -v |
| Connection refused | Host/port đích không lắng nghe hoặc proxy host/port sai | Xác minh proxy endpoint và policy network |
| 401 Unauthorized | Repository manager hoặc repository riêng yêu cầu credentials; server ID/credentials có thể không khớp | Kiểm tra quyền đọc, server ID và credentials trong user settings; không thêm credentials cho Central public nếu không cần |
| 407 Proxy Authentication Required | Proxy cần xác thực hoặc credentials/protocol không đúng | Kiểm tra Maven settings, Gradle properties |
| PKIX path building failed | JDK không tin cậy CA trong certificate chain | Kiểm tra JDK, truststore, TLS inspection và system clock |
| 403 Use https://repo1.maven.org | Dùng hostname legacy hoặc endpoint TLS không được hỗ trợ | Chuyển sang repo1.maven.org hoặc repo.maven.apache.org |
| 403 Forbidden | Endpoint sai, policy/abuse block, open proxy hoặc URL placeholder chưa expand | Đọc response body và URL đầy đủ; kiểm tra egress, build variable |
| 404 Not Found | GAV/path sai, version chưa có hoặc mirror không có component | Kiểm tra GAV, group path, classifier và URL POM |
| 429 Too Many Requests | Traffic tổng hợp vượt ngưỡng consumption | Kiểm tra egress, cache, repository manager và tool bypass |
| 5xx | Repository manager, CDN hoặc dịch vụ upstream tạm thời lỗi | Kiểm tra status page, log manager và retry có backoff |
| Checksum mismatch | Cache hỏng, file tải chưa hoàn tất hoặc proxy thay nội dung | Xác minh checksum từ upstream, kiểm tra cache |

### Phân biệt 403, 429 và 407

- 407 là response của proxy khi xác thực proxy thất bại; nó xảy ra trước khi request tới repository hoàn tất.
- 401 thường đến từ repository manager/repository riêng yêu cầu xác thực; kiểm tra server credentials và repository ID. Nó khác với 407 của proxy.
- 429 là tín hiệu rate limit/consumption. Tìm traffic aggregate, không tăng retry.
- 403 có nhiều nguyên nhân: endpoint TLS legacy, IP bị chặn do traffic vi phạm, open proxy, policy block hoặc build gửi URL có placeholder chưa được expand. Đọc body và URL để phân loại.

Sonatype phân biệt rõ 429 rate limit với 403 block do policy/abuse. Một lỗi 403 không tự động có nghĩa namespace hoặc token publish sai; nếu lỗi xảy ra khi download dependency, hãy kiểm tra Central consumer endpoint và egress trước.

Nguồn: [Sonatype Central — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/), [429 Too Many Requests](https://central.sonatype.org/faq/429-error/) và [SSL Endpoints](https://central.sonatype.org/faq/ssl/).

## 13. Phân biệt lỗi tải dependency với lỗi publish

Một build có thể vừa tải dependency vừa upload deployment. Hai luồng này dùng endpoint và cấu hình khác nhau:

| Hoạt động | Endpoint chính | Cấu hình cần kiểm tra |
| --- | --- | --- |
| Resolve dependency | repo.maven.apache.org hoặc repo1.maven.org, hoặc mirror nội bộ | DNS, outbound 443, proxy, TLS, mirror, repository manager |
| Upload/status deployment | central.sonatype.com Publisher Portal/API | Egress tới Portal host, token, API endpoint, multipart/HTTP response |
| Kiểm tra dịch vụ Central | status.maven.org | Service status và thông báo sự cố |

Nếu Maven tải dependency thành công nhưng upload Portal timeout, không thay mirror Central consumer. Hãy kiểm tra kết nối tới central.sonatype.com và Publisher API riêng. Ngược lại, nếu upload được nhưng resolve dependency thất bại, kiểm tra repository consumer hoặc mirror.

Khi network team tạo outbound allowlist, cung cấp danh sách FQDN và port theo luồng thực tế. Không suy luận rằng mở repo.maven.apache.org:443 là đủ cho mọi plugin, Gradle distribution hoặc Publisher Portal.

## 14. Quy trình chẩn đoán có thể lặp lại

Dùng cùng một URL artifact thử nghiệm để so sánh giữa máy developer, runner CI và repository manager:

1. Ghi lại command, timestamp có timezone, hostname đích và URL path đã redact.
2. Kiểm tra Central status tại https://status.maven.org/.
3. Kiểm tra DNS cho hostname thực tế.
4. Kiểm tra TCP/443 trực tiếp hoặc tới proxy theo policy.
5. Chạy cURL với timeout và verbose để xác định proxy, TLS và HTTP response.
6. Kiểm tra certificate issuer, SAN, validity và system clock nếu TLS thất bại.
7. Chạy mvn -v hoặc ./gradlew --version để biết JDK đang dùng.
8. Kiểm tra Maven effective settings hoặc Gradle repositories/init scripts.
9. Nếu có repository manager, kiểm tra remote URL, cache và log request upstream.
10. Chỉ sau khi mạng và routing đúng mới điều tra tọa độ GAV, classifier, metadata hoặc cache local.

Maven có thể bật log chi tiết:

~~~bash
mvn -e -X -U dependency:resolve
~~~

Gradle:

~~~bash
./gradlew --stacktrace --info dependencies
~~~

Dùng -U của Maven hoặc --refresh-dependencies của Gradle có chủ đích khi nghi metadata/cache stale; chúng có thể tạo thêm request. Không bật refresh liên tục khi Central đang trả 429 hoặc khi upstream đang gián đoạn.

## 15. Thu thập bằng chứng để chuyển cho network/platform team

Một báo cáo tốt giúp đội vận hành tái hiện lỗi mà không cần credentials. Ghi nhận:

- Thời điểm bắt đầu/kết thúc và timezone.
- Máy/runner, môi trường CI, JDK, Maven/Gradle version.
- Hostname đích và port; không cần hard-code IP CDN.
- DNS answer và kết quả TCP test.
- Proxy hostname/port, có TLS inspection hay không; không gửi password proxy.
- HTTP status, response headers/body đã redact.
- Certificate Subject, Issuer, SAN, thời hạn và fingerprint nếu lỗi TLS.
- Command cURL hoặc Maven/Gradle đã bỏ token, user info và secret.
- Egress IP/NAT/proxy path nếu tổ chức cần Sonatype điều tra 403/429.
- Kết quả Central status tại thời điểm lỗi.
- Phạm vi ảnh hưởng: một developer, một runner, một mạng hay mọi môi trường.

Sonatype khuyến nghị cung cấp thông tin curl -v, traceroute và egress IP khi điều tra sự cố kết nối. Egress IP có thể là IP của NAT gateway, proxy, VPN hoặc hosted CI, không nhất thiết là IP máy build. Không gửi file settings.xml nguyên vẹn vì có thể chứa credentials.

## 16. Bài thực hành: phân lớp một lỗi tải Maven dependency

Giả sử CI thất bại khi tải:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

Thực hành:

1. Kiểm tra status.maven.org để biết có sự cố dịch vụ đang được công bố không.
2. Chạy Resolve-DnsName repo.maven.apache.org hoặc nslookup.
3. Chạy Test-NetConnection repo.maven.apache.org -Port 443 trên Windows.
4. Chạy curl.exe -Ivs --connect-timeout 10 --max-time 30 với URL thử nghiệm.
5. Nếu cURL báo certificate error, kiểm tra Issuer/SAN và system clock.
6. Chạy mvn -v để xác định JDK của Maven.
7. Chạy mvn -e -X dependency:resolve và kiểm tra URL, mirror, proxy.
8. Nếu Maven lỗi nhưng cURL thành công, so sánh truststore và proxy config của JVM.
9. Nếu cả hai trả 407, sửa proxy authentication theo hướng dẫn network team.
10. Nếu trả 429, kiểm tra traffic aggregate, cache và các job bypass repository manager.
11. Ghi kết quả vào incident report đã loại bỏ secret.
12. Chỉ đánh dấu lỗi đã khắc phục khi cùng artifact URL tải được qua đúng build tool trong môi trường gặp sự cố.

### Câu hỏi tự kiểm tra

1. Vì sao cần kiểm tra DNS và TCP trước khi điều tra POM?
2. Hai hostname nào của Maven Central được hỗ trợ cho TLS?
3. Vì sao curl thành công không chứng minh Java truststore cũng hoạt động?
4. Maven cấu hình proxy ở file nào và nonProxyHosts phân tách bằng ký tự gì?
5. Gradle cấu hình HTTPS proxy qua những JVM system properties nào?
6. Vì sao TLS inspection của proxy có thể gây PKIX path building failed?
7. Tại sao không nên tắt certificate validation để “sửa nhanh” lỗi TLS?
8. mirrorOf=* ảnh hưởng thế nào tới repository và plugin resolution?
9. 429 khác 403 ở điểm nào?
10. Vì sao cần kiểm tra các tool bypass repository manager khi tổ chức nhận 429?
11. Endpoint consumer khác Publisher Portal ở điểm nào?
12. Thông tin nào cần redact trước khi gửi mvn -X hoặc curl -v output cho đội hỗ trợ?

## 17. Checklist vận hành trước khi kết luận lỗi repository

### Network và DNS

- [ ] Đã xác định đúng hostname và URL mà build tool thực sự gọi.
- [ ] DNS phân giải được hostname theo môi trường build.
- [ ] Outbound TCP/443 được phép theo network policy.
- [ ] Đã xác định request đi trực tiếp hay qua proxy.
- [ ] Đã kiểm tra service status tại status.maven.org.

### Proxy và TLS

- [ ] Proxy host/port/protocol khớp thông tin network team cấp.
- [ ] Proxy credentials được lưu trong user settings/secret manager, không commit.
- [ ] nonProxyHosts chỉ chứa host thực sự cần bypass.
- [ ] Certificate SAN, Issuer và validity đã được kiểm tra.
- [ ] System clock của runner chính xác.
- [ ] JDK thực tế của Maven/Gradle đã được xác định.
- [ ] Truststore chứa public roots và corporate CA được phê duyệt khi cần.
- [ ] Không tắt certificate/hostname validation và không dùng curl -k để vượt lỗi.

### Repository routing và HTTP

- [ ] Consumer dùng endpoint TLS canonical của Central hoặc mirror nội bộ được cấu hình đúng.
- [ ] Publisher Portal/API được phân biệt với repository download endpoint.
- [ ] Maven mirror, active profile, pluginRepositories và credentials ID đã được kiểm tra.
- [ ] Gradle repositories, pluginManagement, init scripts và content filters đã được kiểm tra.
- [ ] Repository manager upstream URL, cache và traffic bypass đã được kiểm tra.
- [ ] HTTP status/body đã được đọc để phân biệt 403, 407, 429, 404 và 5xx.
- [ ] Retry có giới hạn và không làm tăng tải khi gặp rate limit.
- [ ] GAV/path/classifier chỉ được điều tra sau khi xác nhận kết nối và routing.

### Incident evidence

- [ ] Đã lưu timestamp, JDK/build tool version và môi trường gặp lỗi.
- [ ] Đã lưu DNS/TCP/TLS/HTTP result theo từng lớp.
- [ ] Log đã loại bỏ token, password, cookie và thông tin xác thực proxy.
- [ ] Egress IP/proxy path được ghi nhận nếu cần Sonatype điều tra.
- [ ] Có một artifact URL cụ thể để tái hiện lỗi.

## Tài liệu tham khảo chính thức

- [Sonatype Central — Central Status](https://central.sonatype.org/central-status/): kiểm tra tình trạng dịch vụ, sự cố mạng nội bộ và cách thu thập curl/traceroute/egress evidence.
- [Sonatype Central — SSL Endpoints](https://central.sonatype.org/faq/ssl/): hostname TLS chính thức và xử lý endpoint legacy.
- [Sonatype Central — 429 Too Many Requests](https://central.sonatype.org/faq/429-error/): consumption limits, traffic tổng hợp, caching và repository manager.
- [Sonatype Central — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/): policy block, egress IP, traffic bypass và URL placeholder chưa expand.
- [Apache Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html): cấu hình proxy và nonProxyHosts.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): proxy, mirror, profile và server configuration.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): mirrorOf và repository manager proxy.
- [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html): HTTP/HTTPS/SOCKS proxy qua JVM system properties.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): cấu hình proxy khi tải Gradle distribution.
- [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): truststore, certificate validation và TLS debug.




