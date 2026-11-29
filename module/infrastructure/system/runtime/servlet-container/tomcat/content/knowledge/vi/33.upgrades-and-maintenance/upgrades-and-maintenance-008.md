# Kiểm thử hồi quy bằng bản phân phối sạch

> Khi nâng cấp Apache Tomcat, một ứng dụng khởi động thành công chưa đủ để kết luận hệ thống vẫn hoạt động đúng. Thay đổi phiên bản có thể ảnh hưởng đến connector, cách nạp lớp, Servlet API, session, JNDI, TLS, logging hoặc hành vi dừng và khởi động. Kiểm thử hồi quy bằng một bản phân phối sạch giúp phát hiện những thay đổi này trong môi trường có thể tái lập, đồng thời tách lỗi do phiên bản Tomcat mới khỏi lỗi do cấu hình cũ hoặc tệp dư thừa.

Sau bài học này, bạn có thể chuẩn bị một Tomcat instance độc lập từ gói phát hành mới, triển khai cùng một artifact ứng dụng, tái tạo cấu hình cần thiết, xây dựng bộ kiểm thử hồi quy và quyết định có đủ bằng chứng để tiếp tục nâng cấp hay phải dừng lại.

## 1. Bản phân phối sạch giải quyết vấn đề gì?

Kiểm thử hồi quy xác nhận các chức năng đã hoạt động trước khi nâng cấp vẫn đáp ứng yêu cầu sau thay đổi. Với Tomcat, kết quả kiểm thử có thể bị sai lệch nếu môi trường thử nghiệm mang theo các tệp từ lần cài đặt trước: JAR cũ trong `lib`, cấu hình `server.xml` đã chỉnh sửa, cache JSP trong `work`, tệp tạm, ứng dụng mẫu hoặc biến môi trường được thiết lập từ lâu.

Bản phân phối sạch là gói binary chính thức của phiên bản Tomcat đích được giải nén vào một thư mục mới. Các thư viện và script trong `CATALINA_HOME` giữ nguyên như gói phát hành. Instance thử nghiệm dùng một `CATALINA_BASE` riêng, có cấu hình được khởi tạo từ bản phân phối đó rồi bổ sung có kiểm soát những thiết lập mà ứng dụng thực sự cần.

“Sạch” không có nghĩa là chạy ứng dụng mà không có cấu hình. Một ứng dụng production thường cần connector, chứng thư TLS, JNDI DataSource, Realm, giới hạn thread và thiết lập logging. Điều quan trọng là mỗi thiết lập được đưa vào môi trường thử nghiệm một cách có chủ đích, có thể truy vết về nguồn quản lý cấu hình. Không sao chép nguyên thư mục cài đặt cũ sang thư mục mới.

Quy trình nên tạo được ba trạng thái để dễ xác định nguyên nhân:

1. **Tomcat nguyên bản:** gói phát hành mới, cấu hình mặc định, chưa triển khai ứng dụng. Trạng thái này xác nhận package và JVM có thể chạy cùng nhau.
2. **Tomcat có cấu hình cần thiết:** vẫn dùng binary mới, nhưng đã áp dụng các cấu hình đã được rà soát và chuyển đổi. Trạng thái này xác nhận cấu hình tương thích.
3. **Tomcat chạy ứng dụng:** triển khai đúng artifact ứng dụng và kết nối đến các dịch vụ thử nghiệm. Trạng thái này xác nhận hành vi tích hợp của toàn hệ thống.

Nếu bước 1 thất bại, cần kiểm tra gói phát hành, JVM và môi trường chạy. Nếu bước 1 thành công nhưng bước 2 thất bại, phạm vi điều tra tập trung vào cấu hình. Nếu chỉ bước 3 thất bại, hãy kiểm tra ứng dụng, thư viện, dữ liệu và các dịch vụ bên ngoài.

## 2. Phân biệt CATALINA_HOME và CATALINA_BASE

Tomcat hỗ trợ tách phần cài đặt dùng chung khỏi dữ liệu và cấu hình của từng instance. Đây là cơ sở để tạo một môi trường kiểm thử độc lập mà không phải nhân bản hoặc sửa trực tiếp bộ binary.

| Thành phần | Vai trò trong kiểm thử |
|---|---|
| `CATALINA_HOME` | Thư mục giải nén bản phân phối Tomcat đích, chứa `bin`, `lib` và các tài nguyên mặc định của bản phát hành. |
| `CATALINA_BASE` | Thư mục riêng của instance, thường chứa `conf`, `logs`, `temp`, `webapps`, `work` và có thể có `bin` hoặc `lib` riêng khi thật sự cần. |
| WAR của ứng dụng | Artifact được kiểm thử. Dùng cùng một file WAR khi so sánh phiên bản cũ và phiên bản mới để tránh thay đổi đồng thời cả ứng dụng lẫn container. |
| Dịch vụ phụ thuộc | Cơ sở dữ liệu, LDAP, API, message broker hoặc hệ thống lưu trữ được cung cấp bằng môi trường kiểm thử và dữ liệu đã chuẩn bị. |

Ví dụ, `CATALINA_HOME` có thể trỏ đến `/opt/apache-tomcat-new`, còn `CATALINA_BASE` trỏ đến `/srv/tomcat-regression-new`. Việc tách hai đường dẫn giúp tạo nhiều instance kiểm thử trên cùng máy, đồng thời tránh ghi log, cache hoặc file triển khai vào thư mục binary.

Một số nguyên tắc cần giữ:

- Không chép `lib` cũ vào `CATALINA_HOME` mới. Nếu ứng dụng cần thư viện dùng chung, hãy xác định rõ thư viện đó thuộc `WEB-INF/lib`, `CATALINA_BASE/lib` hay một cơ chế nạp lớp khác.
- Không chép `work` và `temp` cũ. Đây là dữ liệu có thể tái tạo; giữ lại chúng có thể che khuất lỗi biên dịch JSP hoặc lỗi cache.
- Không chép toàn bộ `webapps` cũ. Chỉ triển khai artifact cần kiểm thử; tránh vô tình chạy ứng dụng mẫu hoặc ứng dụng quản trị không thuộc phạm vi.
- Không đưa bí mật production vào môi trường thử nghiệm. Dùng tài khoản, mật khẩu, khóa và chứng thư dành riêng cho kiểm thử.
- Không cho instance thử nghiệm dùng chung cổng với Tomcat đang chạy. Cần tách cổng HTTP, HTTPS, shutdown và AJP nếu AJP được bật.

## 3. Chuẩn bị đầu vào và đường cơ sở

Trước khi cài phiên bản mới, hãy ghi lại trạng thái của phiên bản hiện tại. Nếu không có đường cơ sở, nhóm vận hành khó phân biệt một hồi quy mới với lỗi vốn đã tồn tại.

Tập hợp các thông tin sau:

- Phiên bản Tomcat hiện tại và phiên bản đích; loại gói binary được sử dụng.
- Phiên bản và vendor của JDK, các tùy chọn JVM, giới hạn heap và thiết lập GC.
- Artifact WAR chính xác, mã phiên bản hoặc checksum, cấu hình build và các thư viện ứng dụng.
- Cấu hình đang được sử dụng: connector, virtual host, context, Realm, JNDI resource, access log, TLS, proxy và giới hạn tài nguyên.
- Danh sách endpoint quan trọng, luồng nghiệp vụ chính, tài khoản kiểm thử và dữ liệu mẫu.
- Chỉ số hiện tại: tỷ lệ lỗi, throughput, độ trễ p50/p95/p99, số thread, heap, thời gian GC, số kết nối database và mức sử dụng CPU.
- Cách khởi động, dừng, triển khai, gỡ triển khai và khôi phục phiên bản hiện tại.

Đường cơ sở nên được đo trong điều kiện có thể so sánh: cùng artifact, cùng bộ dữ liệu, cùng loại máy hoặc giới hạn tài nguyên, cùng cấu hình dịch vụ phụ thuộc và cùng kịch bản tải. Nếu cần nâng cấp JDK cùng lúc với Tomcat, hãy tách thành các lượt kiểm thử riêng hoặc lập ma trận kết hợp rõ ràng. Thay đổi đồng thời nhiều thành phần làm việc tìm nguyên nhân khó hơn.

### Xác minh gói phát hành

Tải gói binary từ trang phát hành hoặc mirror chính thức của Apache Tomcat. Kiểm tra checksum và chữ ký số theo các tệp xác minh được công bố cùng bản phát hành. Ví dụ trên Linux, nếu nhà phát hành cung cấp tệp chữ ký OpenPGP:

```bash
gpg --verify apache-tomcat-X.Y.Z.tar.gz.asc apache-tomcat-X.Y.Z.tar.gz
```

Nếu có checksum SHA-512 tương ứng:

```bash
sha512sum -c apache-tomcat-X.Y.Z.tar.gz.sha512
```

Trên Windows PowerShell, có thể tính hash của file đã tải:

```powershell
Get-FileHash .\apache-tomcat-X.Y.Z.zip -Algorithm SHA512
```

Đối chiếu giá trị với checksum được công bố cho đúng file và đúng phiên bản. Không dùng kết quả hash tự tính làm bằng chứng xác thực nếu chưa có giá trị tin cậy để so sánh. Ghi lại tên file, phiên bản, nguồn tải và kết quả xác minh để có thể lặp lại quy trình.

Kiểm tra tài liệu của đúng nhánh Tomcat đích để xác nhận phiên bản Java được hỗ trợ, thay đổi cấu hình và các mục cần chú ý trong changelog hoặc migration guide. Đặc biệt, nâng cấp qua ranh giới major version có thể thay đổi API mà ứng dụng biên dịch và sử dụng.

## 4. Tạo instance từ bản phân phối mới

Ví dụ dưới đây dùng Linux và Bash. Thay đường dẫn, phiên bản Java và tên thư mục theo môi trường thực tế. Dùng thư mục mới cho mỗi lần thử nghiệm để kết quả không phụ thuộc vào lần chạy trước.

```bash
export JAVA_HOME=/usr/lib/jvm/java-17
export CATALINA_HOME=/opt/apache-tomcat-X.Y.Z
export CATALINA_BASE=/srv/tomcat-regression-X.Y.Z

install -d "$CATALINA_BASE"/{bin,conf,logs,temp,webapps,work}
cp -a "$CATALINA_HOME/conf/." "$CATALINA_BASE/conf/"

"$CATALINA_HOME/bin/version.sh"
"$CATALINA_HOME/bin/catalina.sh" configtest
```

Lệnh `cp` ở đây lấy cấu hình mặc định từ chính gói mới đã giải nén. Sau đó, nhóm vận hành áp dụng các thay đổi cần thiết vào `CATALINA_BASE/conf`; không lấy nguyên thư mục `conf` cũ thay thế cấu hình sạch. Lệnh `configtest` kiểm tra cấu hình Tomcat trước khi khởi động. Hãy đọc toàn bộ kết quả và xử lý lỗi trước khi triển khai ứng dụng.

Trên Windows PowerShell, cách làm tương đương:

```powershell
$env:JAVA_HOME = 'C:\Java\jdk-17'
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-X.Y.Z'
$env:CATALINA_BASE = 'C:\work\tomcat-regression-X.Y.Z'

@('bin', 'conf', 'logs', 'temp', 'webapps', 'work') | ForEach-Object {
    New-Item -ItemType Directory -Force -Path (Join-Path $env:CATALINA_BASE $_) | Out-Null
}
Copy-Item (Join-Path $env:CATALINA_HOME 'conf\*') (Join-Path $env:CATALINA_BASE 'conf') -Recurse -Force

& (Join-Path $env:CATALINA_HOME 'bin\version.bat')
& (Join-Path $env:CATALINA_HOME 'bin\catalina.bat') configtest
```

Khi `CATALINA_BASE` được đặt, kiểm tra các thư mục và tệp cấu hình mà instance thực sự sử dụng. Không giả định một thay đổi trong `CATALINA_HOME/conf` sẽ tự động tác động đến instance đã có `CATALINA_BASE/conf` riêng.

### Cấu hình cổng riêng

Mở `server.xml` trong `CATALINA_BASE/conf` và chọn các cổng chưa được sử dụng trên máy thử nghiệm. Ví dụ, có thể dùng cổng HTTP `18080`, HTTPS `18443` và shutdown `18005`. Nếu không cần AJP, giữ connector AJP ở trạng thái tắt. Cổng shutdown chỉ nên truy cập được từ môi trường quản trị cục bộ; không mở nó ra mạng bên ngoài.

Nếu Tomcat chạy sau reverse proxy, kiểm thử cả đường truy cập trực tiếp và đường qua proxy. Kiểm tra cấu hình scheme, secure flag, địa chỉ client và các header chuyển tiếp theo kiến trúc thực tế. Chỉ tin các header như `X-Forwarded-For` hoặc `X-Forwarded-Proto` từ proxy được kiểm soát; không để client tùy ý giả mạo thông tin này.

## 5. Chuyển cấu hình có kiểm soát

Sau khi Tomcat nguyên bản khởi động được, hãy lập danh sách cấu hình cần thiết cho ứng dụng. Với mỗi mục, ghi rõ giá trị nguồn, giá trị đích, lý do thay đổi và người hoặc quy trình chịu trách nhiệm xác nhận.

Những khu vực thường cần rà soát gồm:

- **Connector:** cổng, protocol, timeout, giới hạn request, số thread, nén, TLS và thiết lập keep-alive.
- **Engine, Host và Context:** tên host, context path, alias, thư mục triển khai, auto-deploy và quy tắc reload.
- **TLS:** keystore, chuỗi chứng thư, alias, giao thức và cipher suite được phép. Kiểm tra cả thời hạn chứng thư và tên máy chủ.
- **JNDI:** tên resource, driver JDBC, URL, pool size, kiểm tra kết nối, timeout và hành vi khi database mất kết nối.
- **Security:** Realm, authentication, authorization, security constraint, cookie và giới hạn truy cập ứng dụng quản trị.
- **Logging:** cấu hình `logging.properties`, access log, định dạng log, vị trí lưu, quyền ghi và chính sách luân chuyển log.
- **JVM:** heap, GC, system property, timezone, encoding và các tùy chọn mở module nếu ứng dụng thực sự yêu cầu.

Ưu tiên áp dụng cấu hình từ hệ thống quản lý phiên bản hoặc template đã được review. Tránh sửa trực tiếp script khởi động của Tomcat; đặt tùy chọn JVM trong cơ chế dành riêng như `setenv.sh` hoặc `setenv.bat` thuộc instance. Chỉ thêm JAR vào `CATALINA_BASE/lib` khi đã xác định rõ phạm vi dùng chung và tác động của classloader.

Không sao chép mù quáng `server.xml`, `context.xml`, `web.xml` hoặc `logging.properties` từ phiên bản cũ. Cú pháp, mặc định và thuộc tính hỗ trợ có thể thay đổi. So sánh từng cấu hình với tài liệu của phiên bản đích, loại bỏ thuộc tính đã lỗi thời và ghi lại những giá trị cần điều chỉnh.

Sau mỗi nhóm thay đổi, chạy lại `configtest`, khởi động instance và đọc log khởi động. Một cấu hình hợp lệ về cú pháp vẫn có thể sai về ngữ nghĩa, chẳng hạn trỏ nhầm keystore, thiếu JDBC driver hoặc tham chiếu đến resource không tồn tại.

## 6. Triển khai đúng artifact và chuẩn bị dữ liệu

Lấy cùng một WAR đã dùng để đo đường cơ sở. Xác minh checksum trước khi triển khai để chắc chắn hai lần thử nghiệm không vô tình dùng hai bản build khác nhau. Triển khai qua quy trình chuẩn của nhóm hoặc đặt WAR vào thư mục `webapps` nếu cách triển khai đó phù hợp với môi trường.

Không sửa nội dung WAR giữa hai lượt kiểm thử. Nếu cần thay đổi ứng dụng để tương thích với API mới, hãy tạo artifact mới, ghi nhận phiên bản mới và kiểm thử nó như một biến thay đổi riêng. Với các ứng dụng lớn, lưu cả manifest dependency và thông tin build để có thể truy lại chính xác thư viện đã đóng gói.

Chuẩn bị dữ liệu kiểm thử có thể tái tạo:

- Dùng database riêng, schema riêng hoặc snapshot đã được làm sạch dữ liệu nhạy cảm.
- Tạo sẵn tài khoản và quyền cần thiết cho các luồng xác thực, phân quyền và truy cập dữ liệu.
- Dùng endpoint giả lập hoặc sandbox cho API, LDAP, broker và dịch vụ thanh toán.
- Ghi lại trạng thái dữ liệu trước và sau mỗi kịch bản để có thể chạy lại.
- Đảm bảo tác vụ nền, email, webhook hoặc job định kỳ không gửi dữ liệu ra hệ thống thật.

Không kết nối instance thử nghiệm đến database production chỉ để “giống môi trường thật”. Kiểm thử nâng cấp cần kiểm soát được tác động và có khả năng phục hồi dữ liệu. Có thể tái tạo cấu trúc, quyền, dữ liệu mẫu và đặc tính tải của production trong sandbox.

## 7. Xây dựng ma trận kiểm thử hồi quy

Ma trận cần xuất phát từ chức năng thực tế của ứng dụng và các điểm Tomcat có thể tác động. Không phải dự án nào cũng cần tất cả hạng mục; hãy đánh dấu những mục áp dụng, ghi lý do loại trừ và chỉ định bằng chứng cần lưu.

| Nhóm kiểm thử | Kịch bản cần chạy | Bằng chứng đạt |
|---|---|---|
| Khởi động và dừng | Khởi động từ trạng thái dừng, dừng graceful, khởi động lại sau lỗi cấu hình đã sửa | Process ổn định, cổng được mở rồi giải phóng đúng lúc, không có lỗi nghiêm trọng trong log |
| HTTP và HTTPS | Gọi endpoint, redirect, host header, context path, TLS handshake và kiểm tra chứng thư | Status code, header, nội dung phản hồi và chuỗi chứng thư đúng kỳ vọng |
| Triển khai WAR | Deploy, undeploy, redeploy, tải JSP lần đầu và truy cập tài nguyên tĩnh | Ứng dụng sẵn sàng, không lỗi nạp lớp, không còn tài nguyên cũ sau undeploy |
| Servlet và filter | Filter chain, listener, async request, multipart, WebSocket nếu ứng dụng dùng | Luồng request và response giữ đúng hành vi, không có lỗi API hoặc lifecycle |
| Session và cookie | Tạo session, gửi lại cookie, timeout, logout, invalidation và persistence nếu bật | Người dùng giữ đúng trạng thái, cookie có thuộc tính bảo mật phù hợp |
| JNDI và database | Lookup resource, lấy và trả connection, transaction commit/rollback, database gián đoạn | Lookup thành công, pool phục hồi đúng cách, không rò rỉ connection |
| Bảo mật | Authentication, authorization, security constraint, TLS, error page và header bảo mật | Người dùng chỉ truy cập tài nguyên được cấp quyền, dữ liệu nhạy cảm không bị lộ |
| Logging và vận hành | Access log, application log, JMX hoặc metric, health check và log rotation | Log có đủ trường, metric có thể thu thập, cảnh báo phản ánh đúng tình trạng |
| Hiệu năng | Tải ổn định, tải đỉnh, kiểm tra kéo dài và kịch bản đồng thời | Độ trễ, throughput, lỗi, heap, GC và thread nằm trong ngưỡng đã thống nhất |
| Phục hồi | Database hoặc API phụ thuộc mất kết nối, restart instance, triển khai lại sau lỗi | Ứng dụng phục hồi theo thiết kế, không mất dữ liệu ngoài dự kiến |

### Kiểm tra tương thích Servlet API và classloader

Đây là điểm cần quan tâm khi nâng cấp major version. Tomcat 10 chuyển từ namespace `javax.servlet` sang `jakarta.servlet`; ứng dụng được biên dịch cho namespace cũ không thể mặc nhiên chạy như ứng dụng Jakarta. Cần xác định ứng dụng đã được chuyển đổi, dùng công cụ chuyển đổi phù hợp hay vẫn phải chạy trên nhánh Tomcat tương thích cũ. Các thư viện filter, listener, tag library, framework và agent cũng cần tương thích.

Đọc log để tìm `ClassNotFoundException`, `NoClassDefFoundError`, lỗi cast giữa các class cùng tên nhưng do classloader khác nhau, hoặc lỗi khởi tạo listener. Kiểm tra cả JAR được đóng gói trong `WEB-INF/lib` và JAR đặt ở cấp instance. Hai phiên bản của cùng thư viện ở nhiều vị trí có thể tạo xung đột khó tái hiện.

Chạy lại các kịch bản liên quan đến annotation scanning, JSP compilation, Servlet async, multipart upload, WebSocket và các tính năng mà ứng dụng đang sử dụng. Một trang chủ trả về HTTP 200 không chứng minh các luồng này hoạt động.

### Kiểm tra session và cookie

Kiểm tra vòng đời session qua nhiều request, thời gian timeout, logout, invalidation và hành vi khi restart. Nếu hệ thống dùng session persistence hoặc clustering, hãy kiểm tra riêng cấu hình và cơ chế đó. Xác minh cookie có `Secure`, `HttpOnly`, `SameSite`, path và domain theo yêu cầu ứng dụng. Nếu có reverse proxy kết thúc TLS, xác nhận Tomcat nhận biết đúng request gốc là HTTPS để không phát hành cookie thiếu thuộc tính bảo mật.

Không chỉ kiểm tra một người dùng trên một browser. Hãy chạy ít nhất các kịch bản đăng nhập đồng thời, session hết hạn, hai phiên đăng nhập, và truy cập sau khi instance được restart nếu ứng dụng yêu cầu duy trì session.

### Kiểm tra JNDI và connection pool

Xác nhận tên JNDI mà ứng dụng lookup trùng với tên resource được cấu hình. Kiểm tra driver JDBC có mặt đúng classloader, URL và credential trỏ đến sandbox, giới hạn pool phù hợp, validation query hoạt động và connection được trả về sau cả luồng thành công lẫn ngoại lệ.

Một lỗi JNDI có thể chỉ xuất hiện khi một chức năng hiếm được gọi lần đầu. Vì vậy, cần chạy các luồng đọc, ghi, rollback và xử lý timeout. Quan sát số connection đang mượn, số connection nhàn rỗi và log của pool trong thời gian tải kéo dài.

## 8. Chạy kiểm thử theo từng tầng

Chạy từ kiểm tra rẻ và dễ chẩn đoán đến kiểm tra tích hợp có nhiều biến phụ thuộc. Mỗi tầng phải có điều kiện đạt rõ ràng trước khi chuyển sang tầng tiếp theo.

**Tầng 1 — Smoke test.** Khởi động Tomcat, kiểm tra log, gọi health endpoint và xác nhận ứng dụng được deploy. Smoke test giúp phát hiện lỗi cấu hình, cổng, classloading và kết nối cơ bản ngay sau triển khai.

Ví dụ gọi endpoint HTTPS trên máy thử nghiệm:

```bash
curl --fail --silent --show-error \
  --cacert ./test-ca.pem \
  --dump-header response-headers.txt \
  --output response-body.json \
  https://localhost:18443/myapp/health
```

Sử dụng CA thử nghiệm phù hợp để xác minh TLS. Tránh dùng `-k` như một cách làm cho kiểm thử TLS luôn thành công, vì tùy chọn đó bỏ qua xác minh chứng thư và có thể che giấu lỗi cấu hình.

**Tầng 2 — Functional test.** Chạy các luồng nghiệp vụ quan trọng với dữ liệu đã chuẩn bị. Kiểm tra cả kết quả trả về lẫn tác động lên dữ liệu. Với endpoint tạo hoặc cập nhật dữ liệu, xác nhận số bản ghi và trạng thái sau thao tác.

**Tầng 3 — Integration test.** Kiểm tra kết nối database, LDAP, API, broker, file storage và reverse proxy. Thử cả trường hợp dịch vụ phụ thuộc chậm hoặc tạm thời không sẵn sàng. Xác nhận timeout và thông báo lỗi không làm request treo vô hạn.

**Tầng 4 — Security và compatibility test.** Chạy lại xác thực, phân quyền, TLS, cookie, upload file, giới hạn request và các kiểm tra bảo mật hiện có. Đối chiếu với yêu cầu của phiên bản Java và Tomcat đích.

**Tầng 5 — Performance và soak test.** Làm nóng ứng dụng trước khi đo, sau đó chạy tải ổn định, tải đỉnh và một lượt đủ dài để phát hiện tăng dần heap, thread hoặc connection. Dùng cùng kịch bản và cùng dữ liệu khi so sánh với đường cơ sở.

**Tầng 6 — Failure và recovery test.** Mô phỏng một dịch vụ phụ thuộc bị ngắt, restart Tomcat, redeploy ứng dụng và khôi phục dịch vụ. Kiểm tra ứng dụng có phục hồi theo thiết kế hay cần thao tác vận hành bổ sung.

Không chạy tải kiểm thử trên môi trường có thể tác động đến người dùng thật. Giới hạn tốc độ và số worker để tránh tạo tải ngoài dự kiến cho sandbox hoặc dịch vụ dùng chung.

## 9. So sánh kết quả và xác định hồi quy

So sánh phiên bản hiện tại với phiên bản đích bằng cùng một bộ kiểm thử, cùng artifact và cùng điều kiện. Không chỉ so sánh trạng thái pass/fail; cần xem cả nội dung phản hồi, log và chỉ số vận hành.

Các chỉ số thường hữu ích:

- **Tính đúng:** status code, response body, header, dữ liệu được ghi và thứ tự các sự kiện.
- **Độ ổn định:** tỷ lệ request lỗi, số lần restart, exception, thread bị kẹt và connection bị rò rỉ.
- **Hiệu năng:** throughput, p50/p95/p99 latency, CPU, heap, tần suất và thời gian GC.
- **Tài nguyên:** số thread, số connection database, file descriptor, dung lượng log và dung lượng thư mục tạm.
- **Khả năng vận hành:** thời gian khởi động, thời gian dừng graceful, khả năng thu thập metric và chất lượng log.

Ví dụ, nếu phiên bản mới vẫn trả HTTP 200 nhưng p95 tăng gấp đôi, số thread tăng liên tục và connection pool không giảm sau khi tải kết thúc, đây là dấu hiệu cần điều tra. Ngược lại, một thay đổi nhỏ trong thời gian khởi động có thể chấp nhận được nếu nằm trong SLO đã thống nhất và không làm ảnh hưởng readiness của hệ thống.

Đặt ngưỡng trước khi chạy kiểm thử. Ngưỡng có thể dựa trên SLO, mức biến động cho phép hoặc tiêu chí của nhóm vận hành. Tránh chọn ngưỡng sau khi đã thấy kết quả vì điều đó dễ biến một hồi quy thành “đạt” bằng cách nới tiêu chuẩn.

Khi một test thất bại, lưu lại:

1. Phiên bản Tomcat, JDK, checksum WAR và cấu hình instance.
2. Kịch bản, dữ liệu đầu vào, thời điểm chạy và bước tái hiện ngắn nhất.
3. Response, exception, log Catalina, application log và access log liên quan.
4. Chỉ số tài nguyên trước, trong và sau khi lỗi xuất hiện.
5. Kết quả khi chạy lại trên phiên bản cũ với cùng artifact và dữ liệu.

Nếu lỗi chỉ xuất hiện trên bản mới, tạo một thử nghiệm nhỏ để cô lập cấu hình hoặc thành phần gây lỗi. Không thay đổi nhiều tham số cùng lúc. Khi cần sửa cấu hình, ghi lại thay đổi và chạy lại toàn bộ nhóm kiểm thử bị ảnh hưởng cùng các smoke test liên quan.

## 10. Một số dấu hiệu lỗi thường gặp

| Dấu hiệu | Hướng điều tra |
|---|---|
| `Address already in use` | Xác định process đang giữ cổng HTTP, HTTPS, shutdown hoặc AJP; kiểm tra instance khác và cấu hình cổng thử nghiệm. |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Kiểm tra namespace Servlet/Jakarta, dependency trong WAR, thư viện dùng chung và vị trí nạp lớp. |
| Lỗi khởi tạo listener hoặc filter | Đọc stack trace đầy đủ, kiểm tra thứ tự khởi tạo, dependency, cấu hình context và API mà component yêu cầu. |
| JNDI lookup thất bại | Đối chiếu tên resource, phạm vi khai báo, driver JDBC, quyền truy cập và log khi Tomcat khởi tạo resource. |
| TLS handshake thất bại | Kiểm tra chuỗi chứng thư, hostname/SNI, truststore, protocol và cipher suite ở cả client lẫn server. |
| HTTP 404 sau deploy | Kiểm tra context path, tên WAR, cấu hình Host/Context, quyền đọc file và log triển khai. |
| HTTP 503 hoặc request treo | Kiểm tra readiness, thread pool, connection pool, timeout và tình trạng dịch vụ phụ thuộc. |
| JSP lỗi sau khi nâng cấp | Xóa cache `work` của instance thử nghiệm, kiểm tra JSP compiler, JDK và lỗi biên dịch trong log. |
| Heap hoặc số thread tăng liên tục | So sánh tải, thread dump, heap usage, GC và vòng đời tài nguyên; kiểm tra leak session, connection hoặc executor. |

Chỉ xóa `work` hoặc `temp` của instance thử nghiệm khi Tomcat đã dừng và sau khi lưu log cần thiết. Không xóa dữ liệu production để thử một giả thuyết. Nếu lỗi liên quan đến cấu hình, hãy tái hiện bằng bản cấu hình tối thiểu rồi bổ sung từng nhóm thiết lập.

## 11. Kiểm thử quy trình rollback

Một đợt nâng cấp chỉ sẵn sàng khi nhóm vận hành biết cách quay lại phiên bản trước trong giới hạn thời gian phục hồi đã đặt ra. Hãy diễn tập rollback trong môi trường thử nghiệm, gồm cả ứng dụng và dữ liệu.

Quy trình tham khảo:

1. Ghi nhận phiên bản Tomcat hiện tại, JDK, WAR, cấu hình và các biến môi trường.
2. Tạo bản sao lưu hoặc snapshot cho dữ liệu và cấu hình cần thiết; xác nhận có thể đọc lại bản sao lưu.
3. Dừng instance thử nghiệm theo quy trình graceful và xác nhận không còn request đang xử lý.
4. Chuyển traffic thử nghiệm về instance phiên bản cũ hoặc khởi động lại instance cũ bằng artifact và cấu hình đã lưu.
5. Chạy smoke test, functional test trọng yếu và kiểm tra tính toàn vẹn dữ liệu.
6. Ghi lại thời gian phục hồi, bước thủ công, lỗi phát sinh và điều kiện khiến rollback không thể thực hiện.

Đặc biệt chú ý migration database. Khôi phục binary Tomcat không tự động đảo ngược thay đổi schema hoặc dữ liệu do ứng dụng thực hiện. Nếu bản phát hành ứng dụng có migration không tương thích ngược, kế hoạch rollback phải có phương án dữ liệu riêng và được kiểm chứng trước.

## 12. Tiêu chí kết thúc kiểm thử

Trước khi đề xuất triển khai phiên bản mới, tổng hợp kết quả theo một bảng quyết định. Ví dụ:

| Tiêu chí | Điều kiện đạt |
|---|---|
| Package và môi trường | Checksum/chữ ký đã xác minh; phiên bản Java nằm trong phạm vi hỗ trợ; instance sạch khởi động được |
| Cấu hình | `configtest` thành công; các cấu hình đã chuyển đổi được review; không còn cảnh báo chưa xử lý có ảnh hưởng |
| Chức năng | Toàn bộ test trọng yếu pass; các sai khác đã được giải thích và chấp thuận |
| Tích hợp | JNDI, database, proxy và dịch vụ phụ thuộc hoạt động trong sandbox |
| Bảo mật | TLS, xác thực, phân quyền, cookie và quyền truy cập đáp ứng yêu cầu |
| Hiệu năng | Chỉ số nằm trong ngưỡng đã thống nhất; không xuất hiện xu hướng leak hoặc suy giảm kéo dài |
| Vận hành | Logging, monitoring, startup, graceful shutdown và recovery hoạt động |
| Rollback | Quy trình phục hồi đã được diễn tập và đáp ứng mục tiêu thời gian phục hồi |

Nếu một tiêu chí trọng yếu không đạt, kết quả là **chưa sẵn sàng nâng cấp**. Nếu có test không áp dụng, ghi rõ phạm vi và lý do. Nếu có sai khác được chấp nhận, lưu người phê duyệt, ảnh hưởng và điều kiện theo dõi sau triển khai.

Một báo cáo kiểm thử tốt nên đính kèm phiên bản Tomcat/JDK, checksum package và WAR, cấu hình đã áp dụng, danh sách test, kết quả pass/fail, log liên quan, biểu đồ chỉ số, lỗi đã biết và kết quả diễn tập rollback. Những dữ liệu này giúp người khác có thể tái hiện phép thử và đưa ra quyết định dựa trên bằng chứng.

## 13. Bài thực hành

Giả sử một ứng dụng Java đang chạy trên Tomcat hiện tại và nhóm vận hành muốn đánh giá phiên bản Tomcat mới. Hãy thực hiện bài thực hành sau trong một máy hoặc container thử nghiệm riêng:

1. Ghi lại phiên bản Tomcat, JDK, checksum WAR và ba luồng nghiệp vụ quan trọng nhất của ứng dụng.
2. Tải và xác minh gói binary của phiên bản Tomcat đích; giải nén vào một thư mục mới.
3. Tạo `CATALINA_BASE` mới, sao chép cấu hình mặc định từ gói mới và chọn các cổng riêng.
4. Khởi động Tomcat nguyên bản, chạy `configtest`, kiểm tra log và gọi một endpoint đơn giản.
5. Chuyển từng cấu hình cần thiết sang instance mới; ghi lại lý do và kiểm tra lại sau mỗi nhóm thay đổi.
6. Triển khai cùng WAR, kết nối đến database sandbox và chạy các test về đăng nhập, đọc/ghi dữ liệu, session và TLS.
7. Chạy cùng kịch bản trên phiên bản cũ; so sánh kết quả chức năng, p95 latency, tỷ lệ lỗi, heap và số connection.
8. Mô phỏng một lần restart và diễn tập rollback về phiên bản cũ.
9. Viết kết luận theo từng tiêu chí: đạt, không đạt hoặc chưa kiểm tra; đính kèm bằng chứng và bước xử lý tiếp theo.

Khi hoàn thành, bạn cần giải thích được lỗi xuất hiện ở tầng nào: package/JVM, cấu hình Tomcat, ứng dụng hay dịch vụ phụ thuộc. Bạn cũng cần chứng minh rằng kết quả không bị ảnh hưởng bởi JAR, cấu hình hoặc cache sót lại từ lần cài đặt trước.

## Tài liệu tham khảo

- Tài liệu chính thức Apache Tomcat: https://tomcat.apache.org/
- Configuration Reference của đúng nhánh Tomcat đang kiểm thử, đặc biệt các mục Server, Connector, Context, Realm và Valve.
- Migration Guide và changelog của phiên bản đích để rà soát thay đổi API, thuộc tính cấu hình và hành vi mặc định.
- Tài liệu vận hành của JDK đang sử dụng để kiểm tra tương thích JVM, GC và các tùy chọn khởi động.
