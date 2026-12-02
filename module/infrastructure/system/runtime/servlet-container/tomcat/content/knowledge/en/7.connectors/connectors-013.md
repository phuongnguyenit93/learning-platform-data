# Tránh sao chép tham số Connector cũ không còn hiệu lực

Khi nâng cấp Apache Tomcat, việc sao chép nguyên khối `server.xml` từ phiên bản cũ có thể khiến Connector nhận cấu hình đã deprecated, tham số đã bị loại bỏ hoặc giá trị mặc định đã thay đổi. Hậu quả có thể là Tomcat không khởi động, cấu hình bị bỏ qua, TLS không dùng chứng thư mong muốn, hoặc hành vi request khác với môi trường trước khi nâng cấp.

Connector là ranh giới tiếp nhận kết nối và chuyển giao thức HTTP/AJP vào servlet container. Vì vậy, một thuộc tính không còn hiệu lực có thể ảnh hưởng trực tiếp tới TLS, encoding URI, giới hạn header, xử lý request và khả năng chịu tải. Với module học Apache Tomcat từ cấu hình đến vận hành production, bạn cần biết cách kiểm tra từng tham số theo đúng phiên bản thay vì dựa vào một mẫu `server.xml` cũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thuộc tính còn hỗ trợ, deprecated, removed, alias và thuộc tính bị bỏ qua trong một cấu hình cụ thể.
- Nhận diện các nhóm tham số Connector đã thay đổi giữa Tomcat 8.5, 9, 10.0, 10.1 và 11.
- Chuyển cấu hình SSL cũ sang `SSLHostConfig` và `Certificate`.
- Thay APR/Native Connector bằng NIO hoặc NIO2 khi nâng cấp lên phiên bản đã loại bỏ APR Connector.
- Phân biệt thuộc tính đã bị loại bỏ với thuộc tính vẫn hợp lệ nhưng có mặc định mới hoặc chỉ có tác dụng trong một điều kiện.
- Lập quy trình kiểm tra, thử nghiệm và xác nhận cấu hình Connector sau khi nâng cấp.

## 1. Vì sao không nên sao chép nguyên `server.xml` cũ?

`server.xml` chứa nhiều cấu hình gắn với implementation và phiên bản Tomcat: Connector, ProtocolHandler, TLS, giới hạn kết nối, timeout và các thuộc tính xử lý HTTP. Qua các major release, Tomcat có thể:

- Đổi cách tổ chức cấu hình, chuyển một thuộc tính thành phần tử con hoặc chuyển nó sang một thành phần khác.
- Giữ một tên cũ trong một số phiên bản dưới dạng deprecated alias, sau đó loại bỏ alias ở major release tiếp theo.
- Loại bỏ một implementation Connector, trong khi vẫn giữ một phần thư viện hoặc khả năng TLS liên quan.
- Chốt một hành vi bảo mật thành giá trị cố định và loại bỏ thuộc tính từng cho phép nới lỏng hành vi đó.
- Giữ nguyên tên thuộc tính nhưng thay đổi giá trị mặc định hoặc cách diễn giải.

Apache Tomcat khuyến nghị khi chuyển giữa các major version, hãy bắt đầu từ cấu hình mặc định của phiên bản mới rồi áp dụng lại những thiết lập thực sự cần thiết. Khi nâng cấp giữa các minor release trong cùng major version, cấu hình cũ thường có thể giữ lại nhưng vẫn cần kiểm tra các mặc định và phần tử mới. <https://tomcat.apache.org/migration>

## 2. Hiểu đúng trạng thái của một tham số

Không phải mọi thuộc tính cũ đều thuộc cùng một loại. Trước khi sửa `server.xml`, hãy xác định trạng thái của từng thuộc tính trong tài liệu Connector đúng phiên bản.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Supported | Thuộc tính vẫn được hỗ trợ | Giữ nếu đáp ứng yêu cầu và giá trị vẫn phù hợp |
| Deprecated | Vẫn được chấp nhận ở phiên bản hiện tại nhưng đã có cách mới | Chuyển sang cách mới trước lần nâng cấp tiếp theo |
| Removed | Thuộc tính không còn được nhận diện hoặc không còn tác dụng | Xóa và cấu hình bằng cơ chế thay thế nếu có |
| Alias | Tên cũ ánh xạ sang thuộc tính mới trong một số phiên bản | Dùng tên mới và đúng vị trí cấu hình mới |
| Ignored in context | Thuộc tính có thể hợp lệ nhưng không có tác dụng trong điều kiện đang dùng | Sửa cấu hình theo đúng điều kiện hoặc bỏ thuộc tính thừa |
| Default changed | Thuộc tính còn hỗ trợ nhưng giá trị mặc định thay đổi | Đánh giá lại hành vi ứng dụng trước khi giữ hoặc bỏ giá trị tường minh |

Một cấu hình có thể vẫn parse thành công nhưng không có nghĩa mọi thuộc tính đều có tác dụng như mong đợi. Ngược lại, một thuộc tính bị deprecated ở Tomcat 8.5 vẫn có thể chạy được ở phiên bản đó. Phải kiểm tra đúng tài liệu của phiên bản đích và log khởi động.

## 3. Những thay đổi đáng chú ý qua các phiên bản

Bảng dưới đây tóm tắt một số thay đổi có ảnh hưởng trực tiếp đến Connector HTTP. Đây là các ví dụ quan trọng để rà soát khi chuyển cấu hình; không phải danh sách đầy đủ mọi thuộc tính đã thay đổi.

| Thuộc tính hoặc implementation cũ | Mốc thay đổi được tài liệu Tomcat ghi nhận | Hướng xử lý |
|---|---|---|
| SSL attributes đặt trực tiếp trên Connector như `keystoreFile`, `keystorePass`, `clientAuth`, `sslProtocol` | Phần lớn đã deprecated từ Tomcat 8.5; cấu hình hiện đại dùng `SSLHostConfig` và `Certificate`; tài liệu Tomcat 10.1 không còn liệt kê các alias SSL cũ trên Connector | Chuyển cấu hình TLS vào phần tử con phù hợp |
| `Http11AprProtocol` / APR/Native HTTP Connector | Deprecated trong Tomcat 10.0 và bị loại bỏ từ Tomcat 10.1 | Chọn NIO hoặc NIO2; nếu cần OpenSSL, đánh giá cấu hình OpenSSL cho NIO/NIO2 |
| `noCompressionStrongETag` | Deprecated ở Tomcat 8.5, bị loại bỏ từ Tomcat 10; hành vi được cố định để không nén tài nguyên có strong ETag | Xóa thuộc tính cũ; kiểm tra ETag và cache behavior của ứng dụng |
| `rejectIllegalHeaderName` | Deprecated ở Tomcat 8.5, bị loại bỏ từ Tomcat 10; chức năng được hợp nhất vào `rejectIllegalHeader` | Dùng `rejectIllegalHeader` trong phiên bản còn hỗ trợ thuộc tính này |
| `sendReasonPhrase` | Deprecated và được lên kế hoạch loại bỏ ở Tomcat 9; reason phrase không còn được gửi | Xóa thuộc tính và không dựa vào reason phrase trong client hoặc test |
| `allowHostHeaderMismatch` | Có trong Tomcat 10.1 nhưng bị loại bỏ từ Tomcat 11; Tomcat 11 cố định hành vi từ chối mismatch | Xóa thuộc tính và sửa client/proxy gửi Host nhất quán |
| `rejectIllegalHeader` | Có trong Tomcat 10.1 nhưng bị loại bỏ từ Tomcat 11; hành vi từ chối header sai định dạng được cố định | Xóa thuộc tính khỏi Tomcat 11; sửa header không hợp lệ ở client/proxy |

Các mốc trên cần được đọc cùng tài liệu nhánh cụ thể. Đừng suy ra rằng một thuộc tính bị loại bỏ trong Tomcat 11 cũng đã bị loại bỏ ở Tomcat 10.1, hoặc ngược lại. <https://tomcat.apache.org/tomcat-8.5-doc/config/http.html> <https://tomcat.apache.org/tomcat-10.0-doc/config/http.html> <https://tomcat.apache.org/tomcat-10.1-doc/config/http.html> <https://tomcat.apache.org/tomcat-11.0-doc/config/http.html>

## 4. Chuyển SSL attributes cũ sang SSLHostConfig và Certificate

Đây là nhóm thay đổi thường gặp nhất trong các file Connector được sao chép từ cấu hình Tomcat cũ. Từ Tomcat 8.5, phần lớn thuộc tính SSL đặt trực tiếp trên Connector đã deprecated. Chúng từng được ánh xạ vào `SSLHostConfig` mặc định và phần tử `Certificate`. Cách cấu hình hiện đại thể hiện rõ cấu hình TLS theo virtual host/SNI và certificate.

### 4.1. Ví dụ cấu hình kiểu cũ

Một cấu hình NIO cũ có thể trông như sau:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    keystoreFile="conf/server.jks"
    keystorePass="changeit"
    keystoreType="JKS"
    keyAlias="tomcat"
    clientAuth="false"
    sslProtocol="TLS" />
```

Trong Tomcat 8.5, nhiều thuộc tính trên Connector được giữ lại như alias deprecated để ánh xạ sang cấu trúc mới. Tài liệu phiên bản 8.5 liệt kê các alias như `keystoreFile`, `keystorePass`, `keyAlias`, `clientAuth`, `sslEnabledProtocols` và `sslProtocol`. Khi nâng cấp lên phiên bản mới, không nên dựa vào các alias này tiếp tục tồn tại.

### 4.2. Ví dụ cấu hình theo cấu trúc mới

Chuyển thông tin certificate vào `Certificate` nằm trong `SSLHostConfig`:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server.p12"
            certificateKeystorePassword="load-from-secret-store"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

Đường dẫn, mật khẩu, loại keystore và alias trong ví dụ chỉ minh họa. Hãy thay bằng thông tin của môi trường; mật khẩu production cần được quản lý qua cơ chế secret và quyền file thích hợp. Nếu có nhiều hostname/certificate, khai báo nhiều `SSLHostConfig` hoặc `Certificate` theo mô hình SNI thay vì dồn mọi thiết lập vào thuộc tính Connector.

### 4.3. Bảng ánh xạ SSL thường gặp

| Tên cũ trên Connector | Vị trí/thuộc tính mới |
|---|---|
| `keystoreFile` | `Certificate.certificateKeystoreFile` |
| `keystorePass` | `Certificate.certificateKeystorePassword` |
| `keystoreType` | `Certificate.certificateKeystoreType` |
| `keystoreProvider` | `Certificate.certificateKeystoreProvider` |
| `keyAlias` | `Certificate.certificateKeyAlias` |
| `keyPass` | `Certificate.certificateKeyPassword` |
| `clientAuth` | `SSLHostConfig.certificateVerification` |
| `sslEnabledProtocols` | `SSLHostConfig.protocols` |
| `sslProtocol` | `SSLHostConfig.sslProtocol` |
| `ciphers` | `SSLHostConfig.ciphers` |
| `truststoreFile` | `SSLHostConfig.truststoreFile` |
| `truststorePass` | `SSLHostConfig.truststorePassword` |
| `truststoreType` | `SSLHostConfig.truststoreType` |

Một số thuộc tính trust và certificate có thể nằm ở các phần tử khác nhau. Hãy đối chiếu bảng thuộc tính `SSLHostConfig` và `Certificate` của phiên bản đích trước khi di chuyển; không phải mọi thuộc tính SSL đều thuộc cùng một phần tử.

### 4.4. Chú ý khi chuyển APR/Native SSL

Cấu hình APR/Native cũ có thể dùng tên như `SSLCertificateFile`, `SSLCertificateKeyFile`, `SSLCACertificateFile` hoặc `SSLCARevocationFile`. Các tên này được tài liệu Tomcat 8.5 liệt kê trong nhóm APR/Native deprecated và ánh xạ sang thuộc tính của `SSLHostConfig`/`Certificate`.

Tomcat 10.1 không còn APR/Native HTTP Connector. Tuy vậy, điều đó không có nghĩa Tomcat Native/OpenSSL không còn vai trò. NIO và NIO2 vẫn có thể dùng JSSE hoặc OpenSSL tùy runtime và cấu hình. Cần phân biệt **APR Connector** với **OpenSSL TLS implementation dùng cùng NIO/NIO2**; đây là hai vấn đề khác nhau.

## 5. Thay APR/Native Connector bằng NIO hoặc NIO2

Trong Tomcat 8.5 và 10.0, cấu hình có thể dùng `Http11AprProtocol` nếu APR/Native được cài và bật. Tài liệu Tomcat 10.0 đánh dấu APR/Native HTTP Connector deprecated và nêu rõ sẽ bị loại bỏ từ Tomcat 10.1.

Ví dụ cấu hình cũ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11AprProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100" />
```

Với Tomcat 10.1 trở lên, chọn một Java Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Hoặc dùng NIO2 nếu đã kiểm thử:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Không sao chép các tham số đặc thù APR sang NIO/NIO2. Ví dụ `deferAccept` và `ipv6v6only` thuộc nhóm APR/Native trong tài liệu Tomcat 8.5; chúng không phải các thiết lập chung có thể áp dụng cho Java Connector. Nếu cần hành vi tương đương, phải tìm cơ chế tương ứng của NIO/NIO2, hệ điều hành hoặc kiến trúc proxy.

Một khác biệt khác là ánh xạ `protocol="HTTP/1.1"`. Trong Tomcat 8.5, giá trị mặc định có cơ chế auto-switch có thể chọn NIO hoặc APR/Native tùy thư viện native và cấu hình APR. Trong Tomcat 10.1, mặc định `HTTP/1.1` sử dụng Java NIO. Nếu cần xác định rõ implementation sau nâng cấp, khai báo lớp ProtocolHandler tường minh và kiểm tra log startup.

## 6. Phân biệt tham số bị loại bỏ với tham số còn hiệu lực

Một sai lầm phổ biến là xóa mọi thuộc tính có vẻ cũ hoặc đổi tên một thuộc tính vẫn còn được hỗ trợ. Ví dụ, `maxHttpHeaderSize` vẫn được tài liệu Tomcat 10.1 liệt kê. Thuộc tính này đặt giá trị mặc định cho cả `maxHttpRequestHeaderSize` và `maxHttpResponseHeaderSize`; nếu cần giới hạn request và response riêng, hãy dùng hai thuộc tính cụ thể.

| Thuộc tính | Trạng thái cần hiểu | Cách sử dụng |
|---|---|---|
| `maxHttpHeaderSize` | Vẫn được hỗ trợ trong Tomcat 10.1; làm giá trị mặc định cho hai giới hạn request/response | Có thể giữ nếu muốn cùng một giới hạn; dùng thuộc tính riêng nếu cần tách |
| `maxHttpRequestHeaderSize` | Thuộc tính hiện hành | Giới hạn request line và request headers |
| `maxHttpResponseHeaderSize` | Thuộc tính hiện hành | Giới hạn status line và response headers |
| `URIEncoding` | Vẫn được hỗ trợ; mặc định hiện hành là UTF-8 | Chỉ đặt tường minh khi ứng dụng cần encoding khác mặc định và đã kiểm thử |
| `scheme`, `secure` | Vẫn có ý nghĩa trong một số cấu hình; bị bỏ qua khi `SSLEnabled="true"` theo tài liệu hiện hành | Không dùng chúng để ghi đè trạng thái HTTPS của SSL Connector |
| `maxThreads` | Vẫn được hỗ trợ, nhưng bị bỏ qua nếu Connector dùng Executor bên ngoài | Nếu dùng shared Executor, chỉnh thread pool tại Executor |

### 6.1. Ví dụ về giới hạn header

Không cần thay `maxHttpHeaderSize` chỉ vì thấy nó có chữ `HeaderSize`. Nếu muốn giới hạn request 16 KiB nhưng response 8 KiB, cấu hình rõ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="8192" />
```

Trước khi tăng giới hạn header, hãy tính ảnh hưởng bộ nhớ. Tomcat có thể cấp phát vùng đệm theo giới hạn cấu hình cho mỗi request processor; giới hạn quá lớn kết hợp nhiều request đồng thời có thể tiêu thụ heap đáng kể.

### 6.2. Ví dụ về `maxThreads`

Nếu Connector khai báo `executor="tomcatExecutor"`, các thuộc tính thread pool như `maxThreads` và `minSpareThreads` trên Connector không quyết định số worker được dùng. Thread pool phải được cấu hình trong phần tử `Executor`. Vì thế, thấy `maxThreads="500"` trong Connector không có nghĩa thực tế có 500 worker nếu connector đang dùng Executor khác.

## 7. Các thuộc tính đã bị loại bỏ và hành vi được cố định

Một số thuộc tính không còn cần thiết vì Tomcat đã cố định hành vi theo hướng nhất quán hoặc an toàn hơn.

### 7.1. `rejectIllegalHeaderName` và `rejectIllegalHeader`

Trong Tomcat 8.5, `rejectIllegalHeaderName` được đánh dấu deprecated và là alias của `rejectIllegalHeader`. Khi chuyển lên Tomcat 10, hãy dùng tên `rejectIllegalHeader` nếu cần cấu hình hành vi và phiên bản đích còn hỗ trợ.

Trong Tomcat 11, `rejectIllegalHeader` đã bị loại bỏ và hành vi từ chối header sai định dạng được cố định. Nếu client hoặc reverse proxy gửi header không hợp lệ, hãy sửa nguồn gửi header thay vì tìm một tham số Connector cũ để nới lỏng.

### 7.2. `allowHostHeaderMismatch`

Tomcat 10.1 có thuộc tính `allowHostHeaderMismatch`, mặc định `false`, để từ chối trường hợp host trong request line khác host trong header `Host`. Tomcat 11 loại bỏ thuộc tính và cố định hành vi từ chối mismatch. Nếu nâng cấp làm request bị từ chối, hãy kiểm tra proxy, client và cách chúng tạo request target/Host header.

### 7.3. `sendReasonPhrase`

Thuộc tính `sendReasonPhrase` từng cho phép gửi reason phrase trong status line HTTP. Tài liệu Tomcat 8.5 đánh dấu thuộc tính này deprecated và ghi rõ sẽ bị loại bỏ ở Tomcat 9. Client và test nên dựa vào status code, không dựa vào chuỗi reason phrase tùy biến.

### 7.4. `noCompressionStrongETag`

Thuộc tính này từng điều khiển việc nén response có strong ETag. Tài liệu Tomcat 8.5 đánh dấu deprecated và nêu rằng từ Tomcat 10 hành vi sẽ được cố định: tài nguyên có strong ETag không được nén. Khi nâng cấp, kiểm tra cache validator, ETag và response compression của ứng dụng thay vì giữ tham số đã bị loại bỏ.

## 8. Mặc định có thể thay đổi dù tên thuộc tính vẫn còn

Một tham số có thể vẫn hợp lệ nhưng thay đổi giá trị mặc định giữa các phiên bản. Nếu cấu hình cũ không khai báo thuộc tính, ứng dụng thực tế có thể nhận hành vi mới sau nâng cấp.

Ví dụ:

- `maxConnections` của NIO/NIO2 trong tài liệu Tomcat 8.5 có mặc định 10.000; tài liệu Tomcat 10.1 ghi mặc định 8.192.
- `maxParameterCount` trong tài liệu Tomcat 10.1 có mặc định 10.000; tài liệu Tomcat 11 ghi mặc định 1.000.
- `URIEncoding` có mặc định UTF-8 trong tài liệu hiện hành; cấu hình cũ có thể đã đặt tường minh ISO-8859-1 để duy trì hành vi ứng dụng trước đây.

Các thay đổi mặc định này có thể tác động đến kết nối đồng thời, request chứa nhiều parameter hoặc URL có ký tự ngoài ASCII. Đừng tự động thay đổi giá trị tường minh trước khi hiểu tại sao cấu hình cũ được đặt như vậy. Hãy đo và kiểm thử hành vi trước/sau nâng cấp.

## 9. Quy trình rà soát `server.xml` trước khi nâng cấp

Thực hiện theo trình tự sau cho từng Connector:

1. **Ghi nhận phiên bản nguồn và đích:** xác định chính xác Tomcat minor/major, Java runtime và Connector implementation đang chạy.
2. **Sao lưu cấu hình nguồn:** giữ nguyên `server.xml`, Context descriptor và các file TLS liên quan để có thể đối chiếu/rollback.
3. **Tạo cấu hình từ bản mặc định mới:** lấy cấu hình đi kèm đúng phiên bản đích làm cơ sở.
4. **Lập danh sách thuộc tính đang dùng:** ghi tên, giá trị, lý do nghiệp vụ, Connector type và nơi khai báo.
5. **Tra tài liệu đúng phiên bản:** phân loại từng thuộc tính thành supported, deprecated, removed, alias, ignored hoặc changed default.
6. **Chuyển cấu trúc:** di chuyển SSL sang `SSLHostConfig`/`Certificate`, đổi APR sang NIO/NIO2 và loại bỏ thuộc tính đã bị loại bỏ.
7. **So sánh khác biệt mặc định:** đặc biệt kiểm tra timeout, maxConnections, encoding, header/parameter limits và compression.
8. **Chạy kiểm tra cấu hình:** dùng `configtest` và đọc toàn bộ log startup để phát hiện thuộc tính không hợp lệ, cảnh báo deprecated, lỗi keystore hoặc lỗi bind cổng.
9. **Kiểm thử staging:** xác minh TLS handshake, SNI/certificate, URI encoding, request header, upload, keep-alive, compression và proxy behavior.
10. **Xác nhận cấu hình hiệu lực:** kiểm tra log, JMX và hành vi request thực tế; chỉ triển khai production sau khi kết quả phù hợp.

Ví dụ kiểm tra cấu hình trên Linux:

```bash
"$CATALINA_HOME/bin/catalina.sh" configtest
```

Trên Windows:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
```

`configtest` là bước kiểm tra ban đầu. Nó không thay thế khởi động thử, xác minh TLS và kiểm thử request thật. Hãy đọc log để nhận biết cảnh báo về thuộc tính deprecated/không được nhận diện; một số thay đổi có thể không làm tiến trình dừng ngay nhưng khiến cấu hình mong muốn không được áp dụng.

## 10. Kiểm tra hành vi sau khi sửa Connector

Sau khi Tomcat khởi động thành công, kiểm tra theo chức năng thay vì chỉ kiểm tra process Java.

| Nhóm | Kiểm tra |
|---|---|
| ProtocolHandler | Log startup cho biết đúng NIO/NIO2 hoặc implementation dự kiến |
| Cổng và địa chỉ | Socket lắng nghe trên đúng IP/port; firewall và proxy kết nối được |
| TLS | Certificate chain, hostname, SNI, TLS version và cipher được thương lượng đúng |
| HTTP | Status code, request line, Host header, header limits và keep-alive hoạt động như mong muốn |
| Encoding | URL có ký tự tiếng Việt và query string được giải mã đúng |
| Upload | Request multipart, maxPostSize, maxSwallowSize và timeout phù hợp |
| Concurrency | maxThreads, Executor, maxConnections và acceptCount phản ánh năng lực thực tế |
| Proxy | Scheme, secure, proxyName/proxyPort hoặc forwarded headers không tạo URL/redirect sai |
| Compression/cache | Content-Encoding, ETag và cache behavior đúng với client |

Nếu TLS kết thúc tại reverse proxy, kiểm tra giao thức và header ở cả hai chặng. Ví dụ, client dùng HTTPS tới proxy nhưng proxy kết nối HTTP tới Tomcat; trong tình huống đó cần cấu hình proxy metadata/forwarded headers đúng thay vì giả định Connector backend đang trực tiếp xử lý TLS.

## 11. Các lỗi thường gặp khi sao chép cấu hình cũ

**Tomcat không khởi động sau nâng cấp:** tìm thuộc tính không được nhận diện, class ProtocolHandler không tồn tại, APR Connector đã bị loại bỏ, lỗi keystore hoặc cấu trúc XML không phù hợp.

**HTTPS không còn dùng đúng certificate:** cấu hình vẫn đặt `keystoreFile`/`keystorePass` trên Connector cũ hoặc `SSLHostConfig` và alias cũ cùng khai báo gây xung đột. Chuyển sang `Certificate` và xác định SSLHostConfig được dùng cho hostname/SNI.

**Cổng HTTP hoạt động nhưng HTTPS không hoạt động:** kiểm tra `SSLEnabled`, nested `SSLHostConfig`, Certificate, quyền đọc keystore, mật khẩu, TLS provider và log handshake.

**Request có Host header bị từ chối:** kiểm tra request line, `Host` header và reverse proxy. Tomcat 11 cố định việc từ chối mismatch; không tìm cách khôi phục thuộc tính cũ.

**Header không hợp lệ bị trả 400:** kiểm tra header do client/proxy gửi. Trong các phiên bản mới, hành vi strict có thể được cố định và không còn thuộc tính để nới lỏng.

**Ứng dụng nhận URL tiếng Việt sai:** so sánh `URIEncoding`, cấu hình proxy, cách percent-encode và encoding của ứng dụng. Không thay `URIEncoding` một cách ngẫu nhiên để xử lý lỗi chỉ xuất hiện ở query string hoặc request body.

**Số kết nối hoặc tải thay đổi sau nâng cấp:** so sánh giá trị mặc định `maxConnections`, `maxThreads`, `acceptCount`, Executor và timeout. Một tham số không được khai báo trong file cũ vẫn có thể nhận default mới ở phiên bản đích.

**Nén hoặc ETag khác trước:** rà soát `noCompressionStrongETag`, `compression`, `compressibleMimeType`, sendfile và cache headers. Không giữ một thuộc tính đã bị loại bỏ với hy vọng nó còn điều khiển hành vi.

## 12. Bài thực hành: chuyển Connector từ Tomcat 8.5 lên 10.1

Giả sử hệ thống cũ dùng Tomcat 8.5 với APR/Native Connector và TLS attributes đặt trực tiếp trên Connector. Mục tiêu là chuyển sang Tomcat 10.1 dùng NIO và cấu trúc TLS mới.

Thực hiện trong môi trường lab:

1. Lưu `server.xml` cũ và ghi nhận ProtocolHandler, cổng, TLS certificate, cipher, truststore, client authentication, timeout và giới hạn tải.
2. Đối chiếu Connector cũ với tài liệu Tomcat 8.5 để nhận diện SSL aliases deprecated và thuộc tính APR-only.
3. Tạo cấu hình mới dựa trên `server.xml` mặc định của Tomcat 10.1.
4. Thay `Http11AprProtocol` bằng `Http11NioProtocol` hoặc `Http11Nio2Protocol`.
5. Chuyển keystore, key alias, truststore, protocols và client certificate policy sang `SSLHostConfig`/`Certificate`.
6. Loại bỏ thuộc tính APR-only và các tham số đã bị loại bỏ; xác định lại giá trị cho maxConnections, maxThreads và acceptCount.
7. Chạy `configtest`, khởi động staging và kiểm tra log Connector/TLS.
8. Dùng trình duyệt hoặc `curl -v` xác minh certificate, hostname, TLS handshake và response.
9. Kiểm tra URL tiếng Việt, upload, header lớn, keep-alive, compression và request qua reverse proxy.
10. So sánh throughput, p95/p99 latency, error rate, CPU, heap và số kết nối với baseline trước nâng cấp.

Kết quả thực hành cần có bảng mapping thuộc tính cũ → vị trí mới, danh sách thuộc tính đã xóa, giá trị mặc định đã thay đổi và bằng chứng test của Connector mới.

## 13. Checklist rà soát Connector

- [ ] Đã xác định chính xác phiên bản Tomcat nguồn và đích.
- [ ] Đã dùng tài liệu HTTP Connector đúng phiên bản đích.
- [ ] Đã kiểm tra từng thuộc tính: supported, deprecated, removed, alias, ignored hoặc changed default.
- [ ] Đã thay SSL attributes cũ bằng `SSLHostConfig` và `Certificate`.
- [ ] Đã thay APR/Native Connector nếu phiên bản đích không còn hỗ trợ.
- [ ] Đã xóa tham số bị loại bỏ như `sendReasonPhrase`, `noCompressionStrongETag` hoặc các thuộc tính bị hard-code ở phiên bản đích.
- [ ] Đã xác minh `maxHttpHeaderSize` và các giới hạn request/response header theo nhu cầu thực tế.
- [ ] Đã kiểm tra `URIEncoding`, parameter limit, upload limit và timeout.
- [ ] Đã xác minh Executor, `maxThreads`, `maxConnections` và `acceptCount`.
- [ ] Đã chạy `configtest`, đọc log startup và kiểm thử request/TLS ở staging.
- [ ] Đã có cấu hình rollback và kết quả benchmark/functional test trước khi triển khai production.

## 14. Kết luận

Một tham số Connector cũ có thể đã bị deprecated, bị loại bỏ, trở thành alias, bị bỏ qua trong một điều kiện cụ thể hoặc vẫn còn hiệu lực với default mới. Vì vậy, không thể đánh giá cấu hình chỉ bằng cách nhìn tên thuộc tính hoặc việc Tomcat có khởi động thành công hay không.

Khi nâng cấp Tomcat, hãy bắt đầu từ cấu hình mặc định của phiên bản đích, chuyển các cấu hình TLS sang `SSLHostConfig`/`Certificate`, thay APR Connector bằng NIO/NIO2 khi cần và kiểm tra từng thuộc tính theo tài liệu đúng nhánh. Sau đó xác minh log, TLS, HTTP behavior, encoding, giới hạn tài nguyên và hiệu năng trong staging. Cách làm này giúp Connector tiếp tục phục vụ ứng dụng Java web đúng như thiết kế sau mỗi lần nâng cấp.

## Tài liệu tham khảo

- [Tomcat 8.5 HTTP Connector](https://tomcat.apache.org/tomcat-8.5-doc/config/http.html)
- [Tomcat 9 HTTP Connector](https://tomcat.apache.org/tomcat-9.0-doc/config/http.html)
- [Tomcat 10.0 HTTP Connector](https://tomcat.apache.org/tomcat-10.0-doc/config/http.html)
- [Tomcat 10.1 HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Tomcat 11 HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration)
