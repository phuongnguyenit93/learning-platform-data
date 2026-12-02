# Thông tin luồng, thời gian trong `java.security.debug`

## Mục tiêu

Sau bài này, bạn có thể:

- Bật `java.security.debug` bằng các option được JDK 27 hỗ trợ.
- Chọn đúng category để chẩn đoán provider, JCA engine, keystore, certificate path, JAR verification và cấu hình bảo mật.
- Đọc thread ID, thread name, vị trí mã nguồn và timestamp trong từng dòng debug.
- Phân biệt timestamp chẩn đoán với phép đo thời lượng chính xác.
- Nhận biết các option `access` và `policy` đã bị loại bỏ cùng Security Manager.
- Dùng `-XshowSettings:security` để xem security properties, provider và TLS settings.
- Giới hạn output và bảo vệ dữ liệu nhạy cảm trong log chẩn đoán.

## `java.security.debug` dùng để làm gì?

`java.security.debug` là system property điều khiển trace của các thành phần bảo mật trong JDK. Nó hữu ích khi cần tìm hiểu implementation nào đang được gọi, provider nào tham gia, cấu hình bảo mật nào được nạp hoặc quá trình xác thực/chứng thư gặp vấn đề ở bước nào.

Property nhận một hoặc nhiều option, phân tách bằng dấu phẩy. Ví dụ:

```bash
java -Djava.security.debug=provider,properties -jar app.jar
```

Lệnh trên bật trace cho việc lựa chọn/cấu hình security provider và việc đọc file cấu hình `java.security`. Hãy đặt `-Djava.security.debug=...` trước `-jar`, tên main class hoặc module cần chạy để property có hiệu lực ngay từ lúc JVM khởi động.

Để xem danh sách option của đúng runtime đang dùng:

```bash
java -Djava.security.debug=help -version
```

JVM in danh sách option rồi kết thúc, không chạy ứng dụng. Đây là cách kiểm tra đáng tin cậy khi dùng vendor build, bản cập nhật hoặc JDK khác nhau. Danh sách bên dưới là các option được JDK 27 tài liệu hóa.

## Các option được hỗ trợ trong JDK 27

| Option | Phạm vi trace | Khi nào nên dùng |
|---|---|---|
| `all` | Bật toàn bộ option debug được hỗ trợ. | Điều tra ngắn trong môi trường thử nghiệm khi chưa biết thành phần nào liên quan. Output có thể rất lớn. |
| `certpath` | PKIX `CertPathValidator` và `CertPathBuilder`. | Điều tra vì sao chuỗi chứng thư không được xây dựng hoặc xác thực. |
| `configfile` | Nạp file cấu hình JAAS. | Kiểm tra JVM đang đọc cấu hình JAAS nào và quá trình nạp file. |
| `configparser` | Phân tích cú pháp file cấu hình JAAS. | Tìm lỗi cú pháp hoặc cấu trúc trong JAAS configuration. |
| `gssloginconfig` | Cấu hình đăng nhập Java GSS. | Điều tra cấu hình GSS/Kerberos login. |
| `jar` | Xác minh chữ ký JAR. | Điều tra JAR ký số, signature verification hoặc vấn đề xác minh artifact. |
| `jca` | Lớp engine của Java Cryptography Architecture. | Theo dõi việc khởi tạo engine và implementation JCA. |
| `KeyStore` | Hoạt động của KeyStore. | Điều tra việc nạp, truy cập hoặc xử lý keystore. Viết hoa đúng tên option như tài liệu. |
| `logincontext` | Kết quả của `LoginContext`. | Kiểm tra kết quả JAAS login và quá trình đăng nhập. |
| `pcsc` | Java Smart Card I/O và SunPCSC provider. | Điều tra giao tiếp smart card. |
| `pkcs11` | PKCS#11 session manager. | Điều tra session và hoạt động của PKCS#11. |
| `pkcs11keystore` | PKCS#11 KeyStore. | Điều tra truy cập keystore thông qua PKCS#11. |
| `pkcs12` | PKCS12 KeyStore. | Điều tra định dạng và hoạt động PKCS12. |
| `properties` | Đọc file cấu hình `java.security`. | Kiểm tra security properties và cấu hình provider/algorithm được nạp. |
| `provider` | Security provider. | Theo dõi hoạt động provider; có bộ lọc engine cho các JCA engine được hỗ trợ. |
| `securerandom` | `SecureRandom`. | Điều tra việc khởi tạo và sử dụng nguồn số ngẫu nhiên. |
| `sunpkcs11` | SunPKCS11 provider. | Điều tra provider PKCS#11 tích hợp của JDK. |
| `ts` | Timestamping. | Điều tra xử lý timestamping. |
| `x509` | X.509 certificate. | Điều tra thao tác liên quan chứng thư X.509. |

### Các sub-option

Một số category hỗ trợ sub-option:

| Category | Sub-option | Tác dụng |
|---|---|---|
| `certpath` | `ocsp` | Dump trao đổi giao thức OCSP. |
| `certpath` | `verbose` | Hiển thị dump dạng hexadecimal của byte request/response OCSP. |
| `provider` | `engine=<engines>` | Chỉ hiển thị output cho các JCA engine được liệt kê, phân tách bằng dấu phẩy. |
| `x509` | `ava` | Biểu diễn ký tự không in được hoặc không escape trong AVA component bằng chuỗi hexadecimal. |

Các engine được JDK 27 tài liệu hóa cho bộ lọc `provider` gồm `Cipher`, `KDF`, `KeyAgreement`, `KeyGenerator`, `KeyPairGenerator`, `KeyStore`, `Mac`, `MessageDigest`, `SecureRandom` và `Signature`. Hãy dùng `java -Djava.security.debug=help -version` để kiểm tra cú pháp mà runtime hiện tại chấp nhận trước khi áp dụng bộ lọc chi tiết.

## Thông tin luồng và thời gian trong từng dòng output

Trên JDK 27, mỗi dòng debug được định dạng theo cấu trúc:

```text
componentValue[threadId|threadName|sourceCodeLocation|timestamp]: <debug statement>
```

| Thành phần | Ý nghĩa |
|---|---|
| `componentValue` | Tên hoặc giá trị thành phần bảo mật đang ghi log. |
| `threadId` | Thread ID ở dạng hexadecimal. |
| `threadName` | Tên thread đang thực hiện lời gọi tạo log. |
| `sourceCodeLocation` | File mã nguồn và số dòng tạo log, dạng `filename:lineNumber`. |
| `timestamp` | Ngày giờ dạng `yyyy-MM-dd kk:mm:ss.SSS`. |
| `<debug statement>` | Nội dung trace của thành phần bảo mật. |

Ví dụ minh họa định dạng, các giá trị trong ngoặc vuông là placeholder:

```text
provider[7f|main|ProviderConfig.java:123|2026-11-29 10:15:30.125]: <debug statement>
```

Không cần thêm `+thread` hoặc `+timestamp` để có các trường này trên JDK 27. Một số tài liệu JDK cũ từng hướng dẫn nối `+thread` và `+timestamp` vào giá trị property; đó không phải cú pháp cần dùng theo định dạng output hiện hành được JDK 27 công bố.

### Dùng thread ID và thread name để lần theo luồng xử lý

Một thao tác bảo mật có thể đi qua nhiều thread, chẳng hạn request thread gọi service, service gọi provider hoặc tác vụ xác thực chạy trong executor. Khi đối chiếu log:

1. Nhóm các dòng theo `threadId` và `threadName` để nhận biết thread phát sinh trace.
2. Dùng `sourceCodeLocation` để xác định thành phần JDK tạo thông báo.
3. Đối chiếu timestamp để sắp xếp các thông báo theo thời gian.
4. Kết hợp với request ID hoặc correlation ID của ứng dụng nếu cần liên hệ trace bảo mật với một request cụ thể.

Thread ID trong output là thông tin chẩn đoán của thread tại thời điểm ghi log; không dùng nó làm định danh nghiệp vụ lâu dài. Tên thread cũng có thể trùng nhau hoặc thay đổi theo executor và cách đặt tên thread của ứng dụng.

### Timestamp không phải phép đo duration

Timestamp giúp sắp xếp các trace theo thời gian lịch, nhưng không tự cho biết một thao tác kéo dài bao lâu. Không nên lấy hai timestamp rồi coi kết quả là phép đo hiệu năng chính xác, đặc biệt khi log đến từ nhiều máy có đồng hồ không đồng bộ.

Nếu cần đo duration, latency hoặc thời gian chờ của một thao tác, hãy dùng metric của ứng dụng, `System.nanoTime()` trong code đo, hoặc Java Flight Recorder (JFR). `java.security.debug` giúp hiểu trình tự và nguồn phát trace; nó không thay thế công cụ profiling hoặc tracing hiệu năng.

## Chọn category theo vấn đề cần chẩn đoán

### Provider không được chọn như mong đợi

Bật provider tracing:

```bash
java -Djava.security.debug=provider -jar app.jar
```

Nếu cần xem thêm cấu hình security được nạp:

```bash
java -Djava.security.debug=provider,properties -jar app.jar
```

Để xem các provider tĩnh, security properties và TLS settings, dùng thêm `-XshowSettings:security` hoặc category cụ thể:

```bash
java -XshowSettings:security:providers -version
java -XshowSettings:security:properties -version
java -XshowSettings:security:tls -version
```

`-XshowSettings:security:providers` hiển thị cấu hình provider tĩnh, còn `java.security.debug=provider` trace hoạt động provider trong lúc ứng dụng chạy. Hai cách bổ sung thông tin cho nhau.

Nếu ứng dụng dùng JCA engine cụ thể, kiểm tra provider thực tế từ object được tạo:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
System.out.println("Provider: " + cipher.getProvider().getName());
```

`provider` và `jca` giúp lần theo quá trình tìm implementation; `getProvider()` xác nhận provider của instance đã được tạo. Nếu ứng dụng truyền tên provider rõ ràng vào `getInstance`, hãy kiểm tra cả tên đó lẫn provider thực tế.

### Lỗi xác thực certificate hoặc OCSP

Để điều tra PKIX path validation và OCSP:

```bash
java -Djava.security.debug=certpath,ocsp -jar app.jar
```

Khi cần dump chi tiết request/response OCSP:

```bash
java -Djava.security.debug=certpath,ocsp,verbose -jar app.jar
```

`certpath` tập trung vào `CertPathValidator` và `CertPathBuilder`. Nó hữu ích khi xác minh chuỗi chứng thư, trust anchor, path building hoặc OCSP. Đối với TLS handshake nói chung, JSSE có cơ chế debug riêng; `java.security.debug=all` không đồng nghĩa với việc bật mọi trace của JSSE.

### Vấn đề KeyStore, PKCS12 hoặc PKCS#11

Chọn category theo loại keystore/provider:

```bash
java -Djava.security.debug=KeyStore,pkcs12 -jar app.jar
```

Với thiết bị hoặc HSM dùng PKCS#11:

```bash
java -Djava.security.debug=pkcs11,pkcs11keystore,sunpkcs11 -jar app.jar
```

Với `SecureRandom`:

```bash
java -Djava.security.debug=securerandom -jar app.jar
```

Không bật tất cả category PKCS nếu chỉ điều tra một lỗi KeyStore đơn giản; bắt đầu bằng category hẹp rồi mở rộng khi cần.

### JAAS, GSS và Kerberos

Đối với JAAS:

```bash
java -Djava.security.debug=configfile,configparser,logincontext -jar app.jar
```

Đối với Java GSS/Kerberos, JDK 27 còn tài liệu hóa các system property riêng:

| Property hoặc biến môi trường | Phạm vi |
|---|---|
| `sun.security.jgss.debug=true` | JGSS framework. |
| `sun.security.krb5.debug=true` | Java Kerberos 5 mechanism. |
| `sun.security.spnego.debug=true` | Java SPNEGO mechanism. |
| `sun.security.nativegss.debug=true` | Native JGSS bridge. |
| `SSPI_BRIDGE_TRACE=true` | SSPI bridge trên Windows. |

Ví dụ:

```bash
java -Dsun.security.jgss.debug=true \
     -Dsun.security.krb5.debug=true \
     -jar app.jar
```

Các property GSS này là kênh debug riêng, không phải sub-option của `java.security.debug`. Debug GSS/Kerberos có thể chứa thông tin nhạy cảm; chỉ bật trong môi trường kiểm soát và trong thời gian cần thiết.

## Permission tracing và Security Manager: điều gì đã thay đổi?

Nhiều tài liệu Java cũ hướng dẫn dùng các option:

```text
access
policy
```

Trong các JDK cũ, `access` trace kết quả `AccessController.checkPermission`, còn `policy` trace việc nạp policy và cấp permission. Đây là cơ chế gắn với mô hình Security Manager.

JEP 411 deprecated Security Manager for removal từ JDK 17. JEP 486 vô hiệu hóa vĩnh viễn Security Manager từ JDK 24. Vì thay đổi đó:

- Không thể bật Security Manager khi khởi động JVM hoặc cài custom Security Manager lúc runtime.
- `System.setSecurityManager(...)` ném `UnsupportedOperationException`; `System.getSecurityManager()` trả `null`.
- Các phương thức `AccessController.doPrivileged(...)` thực thi action ngay, như khi không có Security Manager.
- `AccessController.checkPermission(...)` luôn ném `AccessControlException` trong JDK 24 trở lên.
- Các system property/policy liên quan Security Manager không còn được hỗ trợ.
- Hai option `access` và `policy` của `java.security.debug` đã bị loại bỏ.

Vì vậy, trên JDK 27 không dùng các ví dụ cũ như:

```bash
java -Djava.security.debug=access,failure MyApp
java -Djava.security.debug=policy MyApp
```

Đây không phải cách chẩn đoán permission còn được hỗ trợ. Việc thêm `access` hoặc `policy` vào property không khôi phục Security Manager và không tạo ra permission trace như các JDK trước.

### Vậy chẩn đoán lỗi quyền truy cập bằng cách nào?

Trước tiên, xác định lớp quyền truy cập đang thất bại:

| Loại vấn đề | Cách điều tra phù hợp |
|---|---|
| Quyền nghiệp vụ của người dùng hoặc service | Bổ sung audit log ở tầng authorization của ứng dụng: principal, resource, action, quyết định allow/deny và correlation ID; không ghi credential. |
| Quyền file, socket hoặc process của hệ điều hành | Kiểm tra OS user/group, ACL, filesystem permission, container mount, SELinux/AppArmor hoặc sandbox của nền tảng. Đọc exception cụ thể như `AccessDeniedException`. |
| Provider/JCA implementation | Dùng `provider`, `jca`, `properties`, `KeyStore` hoặc category chuyên biệt phù hợp. |
| Certificate path/trust | Dùng `certpath`, có thể kèm `ocsp` hoặc `verbose`. |
| JAR signature | Dùng `jar`. |
| JAAS/GSS/Kerberos | Dùng `configfile`, `configparser`, `logincontext` hoặc các GSS debug property tương ứng. |

`SecurityException` vẫn có thể được API hoặc code ứng dụng ném ra vì các lý do riêng. Không nên mặc định mọi `SecurityException` trên JDK 27 đều là kết quả của một Security Manager hoặc policy file. Hãy đọc stack trace, xác định API tạo exception và kiểm tra cơ chế authorization thực tế của hệ thống.

## Phân biệt `java.security.debug` với các kênh debug khác

| Công cụ hoặc property | Mục đích |
|---|---|
| `java.security.debug` | Trace các security component được liệt kê trong JDK 27, ví dụ provider, JCA, certpath, KeyStore, JAAS và JAR verification. |
| `-XshowSettings:security` | In security properties, provider tĩnh và TLS settings; có các subcategory `all`, `properties`, `providers`, `tls`. |
| JSSE debug (`javax.net.debug`) | Trace SSL/TLS/DTLS handshake và các chi tiết giao thức tương ứng. Đây là kênh riêng. |
| JGSS/Kerberos debug properties | Trace GSS, Kerberos, SPNEGO và bridge native. |
| Application audit log | Ghi quyết định authorization nghiệp vụ và thông tin request theo hợp đồng ứng dụng. |
| OS/container audit và permission tools | Điều tra quyền filesystem, socket, process và sandbox do hệ điều hành/nền tảng áp dụng. |

Không bật `java.security.debug=all` rồi giả định đã có toàn bộ TLS, GSS, OS permission hoặc application authorization trace. Chọn đúng công cụ cho lớp cần điều tra.

## Bảo vệ dữ liệu nhạy cảm trong debug output

Security debug output có thể chứa thông tin về provider, certificate, keystore, alias, đường dẫn file, principal, cấu hình JAAS, chi tiết OCSP hoặc dữ liệu xác thực. Tài liệu JDK 27 cũng cảnh báo debug JGSS có thể chứa thông tin nhạy cảm.

Thực hiện các nguyên tắc sau:

1. **Chỉ bật category cần thiết.** Bắt đầu bằng `provider`, `certpath` hoặc `KeyStore`; chỉ dùng `all` khi có lý do rõ ràng.
2. **Giới hạn thời gian.** Bật debug trong một lần tái hiện lỗi hoặc một khoảng kiểm tra được kiểm soát, sau đó gỡ property.
3. **Giới hạn người đọc log.** Dùng quyền file và quyền truy cập log phù hợp với dữ liệu bảo mật.
4. **Không công khai log thô.** Trước khi gửi cho nhà cung cấp hoặc đưa vào ticket, rà soát certificate detail, principal, alias, hostname, đường dẫn và thông tin hạ tầng.
5. **Không log secret ứng dụng.** Tránh ghi password, private key, token, session cookie hoặc credential do ứng dụng quản lý.
6. **Giữ correlation ID thay cho credential.** Dùng request ID hoặc mã định danh đã được phép chia sẻ để liên kết log.
7. **Kiểm soát dung lượng.** Category rộng và `verbose` có thể tạo rất nhiều output; dùng file rotation và giới hạn thời gian thu thập.

Ví dụ ghi trace provider vào file trong một lần tái hiện:

```bash
java -Djava.security.debug=provider,properties \
     -jar app.jar 2> security-debug.log
```

Lệnh trên chuyển stderr vào file trên shell kiểu POSIX. Trên PowerShell có thể dùng `2> security-debug.log` tương tự. Bảo vệ file log như dữ liệu vận hành nhạy cảm và xóa hoặc lưu trữ theo chính sách sau khi điều tra.

## Quy trình chẩn đoán có kiểm soát

1. Ghi nhận JDK vendor/build, command line, OS/container và thao tác gây lỗi.
2. Chạy `java -Djava.security.debug=help -version` để xác nhận option có trên runtime.
3. Chọn một hoặc hai category hẹp phù hợp với lỗi; không bắt đầu bằng `all` trong production.
4. Nếu cần xem provider hoặc TLS settings tĩnh, chạy `-XshowSettings:security:providers` hoặc subcategory tương ứng.
5. Khởi chạy ứng dụng với `-Djava.security.debug=...` và thu thập log trong thời gian ngắn.
6. Đọc thread ID, thread name, source location và timestamp để lần theo trình tự.
7. Đối chiếu với exception, cấu hình, provider thực tế và log ở tầng ứng dụng/OS.
8. Loại bỏ debug property, bảo vệ hoặc xóa log sau khi hoàn tất.

## Lỗi thường gặp

- **Dùng `access` hoặc `policy` trên JDK 27:** hai option đã bị loại bỏ từ JDK 24 cùng Security Manager.
- **Nghĩ `java.security.debug=all` bao gồm mọi security subsystem:** JSSE, JGSS, OS permissions và application authorization có kênh debug riêng.
- **Dùng `+thread` và `+timestamp` theo tài liệu cũ:** JDK 27 đã tự đưa thread ID, thread name, caller location và timestamp vào mỗi trace statement.
- **Coi timestamp là duration:** timestamp giúp sắp xếp sự kiện; dùng JFR hoặc công cụ đo thời gian cho latency/duration.
- **Bật `all` lâu dài:** output lớn, khó phân tích và có thể chứa dữ liệu nhạy cảm.
- **Nhầm `provider` với danh sách provider tĩnh:** dùng `-XshowSettings:security:providers` để xem cấu hình tĩnh và `provider` để trace hoạt động.
- **Coi mọi `SecurityException` là lỗi Security Manager:** xác định API và cơ chế authorization thực sự tạo exception.
- **Dùng debug log thay audit log:** trace implementation không phải nhật ký nghiệp vụ bền vững hoặc đầy đủ.
- **Chia sẻ log thô:** rà soát certificate, principal, alias, đường dẫn và thông tin hạ tầng trước khi chia sẻ.

## Kết luận

Trong JDK 27, `java.security.debug` cung cấp các category chuyên biệt cho provider, JCA, certpath, KeyStore, JAAS, JAR verification và các implementation bảo mật khác. Mỗi dòng trace tự bao gồm thread ID, thread name, vị trí mã nguồn và timestamp, nhờ đó có thể lần theo luồng thực thi và trình tự sự kiện. Đây là dữ liệu chẩn đoán, không phải phép đo duration. Security Manager đã bị vô hiệu hóa từ JDK 24; các option `access` và `policy` đã bị loại bỏ nên không còn dùng để trace permission. Hãy chọn category hẹp, dùng `-XshowSettings:security` khi cần xem cấu hình, chuyển việc điều tra permission sang application/OS authorization phù hợp và bảo vệ debug output như dữ liệu nhạy cảm.

## Tài liệu tham khảo

- [Java SE 27 API — `java.security.debug`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/doc-files/debug-system-property.html) — danh sách option hiện hành và định dạng trace có thread ID, caller và timestamp.
- [Oracle Java SE 27 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/27/security/troubleshooting-security.html) — option `java.security.debug`, output format, `-XshowSettings:security` và các property debug JGSS.
- [Oracle Java SE 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — Security Manager bị vô hiệu hóa từ JDK 24 và loại bỏ option `access`/`policy`.
- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — lịch sử deprecated Security Manager từ JDK 17.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — quyết định vô hiệu hóa Security Manager trong JDK 24.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — cú pháp system property và `-XshowSettings:security`.
- [Oracle Java SE 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — JCA engine và cách chọn provider implementation.
