# Tham số cấu hình bị đổi, bỏ hoặc thay ngữ nghĩa

Khi nâng cấp Apache Tomcat, một cấu hình `server.xml` vẫn có thể đọc được nhưng không còn tạo ra hành vi giống phiên bản trước. Nguyên nhân thường nằm ở bốn nhóm: thuộc tính được đổi tên, giá trị mặc định thay đổi, ý nghĩa của thuộc tính được mở rộng hoặc thu hẹp, và tính năng hay thành phần cấu hình bị loại bỏ. Nếu chỉ kiểm tra Tomcat có khởi động hay không, các khác biệt này rất dễ lọt qua và xuất hiện thành lỗi đăng nhập, lỗi upload, HTTP 400/403, thay đổi cache hoặc lỗi kết nối từ reverse proxy.

Bài học này hướng dẫn cách tìm và xử lý các khác biệt đó khi vận hành Tomcat. Các mốc phiên bản dưới đây là những ví dụ cụ thể được ghi trong tài liệu phát hành của Apache Tomcat. Khi thực hiện một lần nâng cấp thật, luôn đối chiếu đúng phiên bản nguồn và phiên bản đích vì thay đổi có thể được bổ sung trong một bản vá nhỏ.

## Vì sao cấu hình cũ có thể đổi hành vi

Tomcat lưu cấu hình ở nhiều nơi. `conf/server.xml` điều khiển Server, Service, Engine, Host và Connector; `conf/context.xml` cung cấp cấu hình Context mặc định; các file Context riêng điều khiển từng ứng dụng; `conf/web.xml` chứa mặc định cho web application; còn `conf/catalina.properties` và tham số JVM cung cấp classloader, property và thiết lập runtime. Một lần nâng cấp có thể tác động đến nhiều lớp trong số đó.

Một thuộc tính không xuất hiện trong XML thường có nghĩa là Tomcat sử dụng giá trị mặc định của phiên bản đang chạy. Vì vậy, nếu bản mới đổi mặc định từ `10000` xuống `1000`, một file cấu hình không ghi thuộc tính đó sẽ tự động nhận hành vi mới. Ngược lại, nếu file cũ ghi rõ `10000`, giá trị tường minh này thường tiếp tục được áp dụng và có thể che khuất mặc định an toàn mới. Cả hai trường hợp đều cần được kiểm tra có chủ đích.

Hãy phân biệt bốn dạng thay đổi sau:

| Dạng thay đổi | Biểu hiện | Việc cần làm |
|---|---|---|
| Đổi tên hoặc alias | Tên cũ được đánh dấu deprecated, tên mới thay thế | Chuyển sang tên mới, xác định bản cuối cùng còn hỗ trợ tên cũ |
| Đổi mặc định | XML không đổi nhưng hành vi thay đổi | So sánh giá trị mặc định ở cả hai phiên bản và kiểm thử hành vi phụ thuộc |
| Đổi ngữ nghĩa | Thuộc tính vẫn tồn tại nhưng tác động rộng hơn hoặc khác trước | Đọc mô tả của phiên bản đích, kiểm tra các trường hợp biên |
| Loại bỏ | Thành phần hoặc thuộc tính không còn được hỗ trợ | Xóa cấu hình cũ và chuyển sang cơ chế được hỗ trợ |

## Quy trình đối chiếu trước khi nâng cấp

### 1. Chốt phiên bản nguồn, phiên bản đích và Java

Ghi lại phiên bản Tomcat đầy đủ, phiên bản Java, connector đang sử dụng, các thư viện native và cách triển khai ứng dụng. Không chỉ ghi `Tomcat 9` hay `Tomcat 10`; cần lưu cả số bản vá, ví dụ `9.0.x` cụ thể, vì thay đổi về mặc định có thể xuất hiện giữa hai bản vá cùng nhánh.

Kiểm tra yêu cầu Java trước khi so sánh cấu hình. Tomcat 10.1 yêu cầu Java 11 trở lên; Tomcat 11 yêu cầu Java 17 trở lên. Nếu `CATALINA_HOME` và `CATALINA_BASE` được tách riêng, hãy ghi nhận cả hai: bản phân phối mới có thể thay đổi các file mẫu trong `CATALINA_HOME`, trong khi cấu hình thực tế vẫn nằm ở `CATALINA_BASE`.

### 2. So sánh cấu hình theo đúng phiên bản

Với nâng cấp trong cùng nhánh lớn, có thể giữ cấu hình hiện tại làm điểm xuất phát, nhưng phải đối chiếu các file cấu hình mẫu và migration guide. Với chuyển sang nhánh lớn khác, hãy bắt đầu từ cấu hình mặc định của phiên bản mới rồi áp dụng lại từng tùy chỉnh đã được kiểm chứng. Apache Tomcat khuyến nghị cách làm này thay vì sao chép nguyên bộ cấu hình cũ sang nhánh lớn mới.

Nếu có bản source của Tomcat, có thể so sánh thư mục `conf` giữa hai tag:

```bash
git diff <old-tag> <new-tag> -- conf/
```

Nếu không dùng Git, so sánh các file mẫu của hai bản phân phối và migration guide tương ứng. Tập trung vào `server.xml`, `context.xml`, `web.xml`, `catalina.properties`, các file Context riêng và cấu hình logging. Không kết luận rằng cấu hình tương thích chỉ vì XML vẫn parse thành công.

### 3. Lập bảng kiểm kê thuộc tính

Với mỗi thuộc tính quan trọng, ghi lại vị trí cấu hình, giá trị hiện tại, giá trị mặc định của phiên bản nguồn, giá trị mặc định của phiên bản đích, tình trạng hỗ trợ và phép kiểm thử liên quan. Đánh dấu rõ giá trị nào được khai báo tường minh và giá trị nào đang được kế thừa từ mặc định.

Ưu tiên các cấu hình ảnh hưởng đến ranh giới bảo mật và giao thức: AJP, địa chỉ bind, header HTTP, URI, số lượng tham số, kích thước request, TLS, cookie, session và proxy. Sau đó kiểm tra các cấu hình ảnh hưởng đến hiệu năng như thread pool, connection limit, executor và cache.

### 4. Kiểm tra log khởi động và hành vi thực tế

Khởi động phiên bản đích trong môi trường thử nghiệm với cấu hình đã chuyển đổi. Đọc toàn bộ log khởi động để tìm thuộc tính không còn được nhận diện, cảnh báo deprecated, connector không khởi tạo và lỗi đọc chứng thư. Sau đó kiểm tra hành vi qua HTTP request và ứng dụng thực tế. Một tiến trình ở trạng thái running không chứng minh rằng mọi thuộc tính đều còn hiệu lực.

## Những thay đổi cấu hình cần biết

### 1. `URIEncoding`: mặc định UTF-8 thay cho ISO-8859-1

Khi chuyển từ Tomcat 7 sang Tomcat 8.0, mặc định `URIEncoding` của HTTP và AJP Connector đổi từ `ISO-8859-1` sang `UTF-8` nếu chế độ strict servlet compliance không được bật. Khi `org.apache.catalina.STRICT_SERVLET_COMPLIANCE=true`, mặc định vẫn là `ISO-8859-1` để giữ hành vi tương thích.

Thuộc tính này điều khiển cách Tomcat giải mã các byte `%xx` trong path và query của URI. Nó không phải thiết lập encoding cho phần thân form POST. Vì thế, một URL chứa tên tiếng Việt hoặc ký tự ngoài ASCII có thể được giải mã khác sau nâng cấp, trong khi dữ liệu form POST lại chịu ảnh hưởng bởi cơ chế encoding của request body.

Nếu ứng dụng cần hành vi ổn định, cấu hình rõ ràng trên Connector:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    URIEncoding="UTF-8" />
```

Kiểm thử các URL có dấu, ký tự `%2F` hoặc ký tự được percent-encode, cả query string lẫn path. Đồng thời kiểm tra ứng dụng đặt encoding cho request body đúng thời điểm trước khi đọc tham số. Không dùng `URIEncoding` để thay thế việc cấu hình encoding của form.

### 2. AJP: `requiredSecret` đổi thành `secret` và mặc định bảo mật chặt hơn

Từ Tomcat 8.5.51 và 9.0.31, AJP Connector có một số thay đổi bảo mật quan trọng:

- `requiredSecret` được deprecated và thay bằng `secret`.
- Thuộc tính `secretRequired` được bổ sung, mặc định là `true`. Connector sẽ không khởi động nếu không có `secret` hợp lệ.
- Địa chỉ bind mặc định chuyển sang loopback thay vì lắng nghe trên mọi interface.
- Cấu hình AJP mặc định trong `server.xml` được comment để tránh bật AJP ngoài ý muốn.
- `allowedRequestAttributesPattern` được bổ sung; request mang thuộc tính không được cho phép có thể bị trả về HTTP 403.

Cấu hình cũ có thể trông như sau:

```xml
<Connector
    protocol="AJP/1.3"
    port="8009"
    requiredSecret="${ajp.secret}" />
```

Chuyển sang thuộc tính mới và khai báo rõ địa chỉ lắng nghe:

```xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secret="${ajp.secret}"
    secretRequired="true" />
```

`secretRequired="false"` chỉ cho phép Connector khởi động khi không khai báo `secret`; nó không vô hiệu hóa việc đối chiếu secret nếu `secret` đã được cấu hình. Khi có secret, worker phía web server vẫn phải gửi đúng giá trị. Chỉ cân nhắc bỏ secret trên mạng được kiểm soát chặt và không thể truy cập từ vùng không tin cậy. AJP cho phép thao tác sâu hơn HTTP Connector nên cần giới hạn địa chỉ bind, firewall và quyền truy cập mạng.

Nếu reverse proxy gửi các request attribute tùy chỉnh, hãy kiểm kê chính xác tên thuộc tính cần dùng và cấu hình `allowedRequestAttributesPattern` chỉ cho phép các giá trị đó. Không mở pattern rộng chỉ để làm hết lỗi 403; trước hết xác định request attribute nào đang được gửi và thành phần nào tạo ra nó.

### 3. `maxParameterCount`: mặc định giảm từ 10.000 xuống 1.000

Tomcat giảm mặc định `maxParameterCount` từ `10000` xuống `1000` trong các mốc sau:

| Nhánh | Bản phát hành áp dụng mặc định mới |
|---|---:|
| Tomcat 9.0.x | 9.0.74 trở đi |
| Tomcat 10.1.x | 10.1.8 trở đi |
| Tomcat 11.0.x | 11.0.0-M5 trở đi |

Thuộc tính này giới hạn số lượng tham số mà container tự động phân tích từ request. Ứng dụng có form lớn, query string dài hoặc gửi nhiều trường động có thể không còn nhận đủ tham số sau khi nâng cấp. Biểu hiện thường gặp là một số giá trị biến mất, dữ liệu cuối danh sách không được xử lý hoặc luồng xử lý tham số báo lỗi tùy phiên bản và API.

Nếu nghiệp vụ thực sự cần nhiều hơn 1.000 tham số, hãy đặt giới hạn tường minh sau khi đo dữ liệu hợp lệ:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    maxParameterCount="3000" />
```

Con số `3000` chỉ là ví dụ; hãy chọn giới hạn theo request thực tế và khả năng tài nguyên. Không đặt giới hạn vô hạn để né lỗi vì giới hạn tham số là một phần của bảo vệ tài nguyên trước request bất thường. Kiểm thử cả request hợp lệ ở sát ngưỡng và request vượt ngưỡng.

Khi chuyển lên Tomcat 11, cần chú ý thêm thay đổi của Jakarta Servlet 6.1: các phương thức đọc tham số có thể ném runtime exception nếu việc phân tích tham số gặp lỗi. `FailedRequestFilter` đã bị loại bỏ vì API mới cho phép báo lỗi theo cách đó. Nếu ứng dụng đang dựa vào filter này, hãy cập nhật luồng xử lý lỗi tại nơi đọc tham số và trả phản hồi phù hợp cho client.

### 4. Kích thước HTTP header: tách giới hạn request và response

Các bản Tomcat mới bổ sung `maxHttpRequestHeaderSize` và `maxHttpResponseHeaderSize` để đặt giới hạn riêng cho header request và response. `maxHttpHeaderSize` vẫn cung cấp giá trị mặc định chung cho hai thuộc tính này; nếu thuộc tính riêng không được khai báo, nó kế thừa giá trị chung. Mặc định chung là 8 KiB.

Ví dụ, nếu hệ thống cần request header lớn hơn do cookie hoặc token, nhưng response header vẫn giữ giới hạn nhỏ:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    maxHttpRequestHeaderSize="16384"
    maxHttpResponseHeaderSize="8192" />
```

Giới hạn request được tính theo byte nhận vào, gồm request line, tên header, giá trị header, khoảng trắng và ký tự xuống dòng. Tăng giới hạn có thể làm tăng bộ nhớ dành cho mỗi request processor; vùng đệm được tái sử dụng nên mức tiêu thụ cần được đánh giá theo số request đồng thời. Trước khi tăng giới hạn, hãy kiểm tra cookie có bị phình to, proxy có thêm header lặp hoặc ứng dụng có tạo token bất thường hay không.

Kiểm thử request có header sát ngưỡng, response có nhiều `Set-Cookie`, và request đi qua đúng chuỗi load balancer/reverse proxy của production. Hai phía có thể có giới hạn khác nhau; tăng giới hạn ở Tomcat không giúp nếu proxy từ chối request trước khi chuyển tiếp.

### 5. Kiểm tra HTTP header: đổi tên, đổi mặc định và loại bỏ tùy chọn

`rejectIllegalHeaderName` được thay bằng `rejectIllegalHeader`. Trong Tomcat 9, tên cũ là alias deprecated; tên cũ đã bị loại bỏ từ Tomcat 10. Thuộc tính mới kiểm soát việc từ chối request có tên hoặc giá trị header không hợp lệ bằng HTTP 400 hay bỏ qua header đó.

Hai thuộc tính `rejectIllegalHeader` và `allowHostHeaderMismatch` cũng có thay đổi về mặc định. Từ Tomcat 8.5.100, mặc định được siết chặt: `rejectIllegalHeader=true` và `allowHostHeaderMismatch=false`. Đến Tomcat 11, cả hai tùy chọn cấu hình này bị loại bỏ; hành vi được cố định theo các giá trị đó. Vì vậy, cấu hình từng cho phép header không hợp lệ hoặc Host header không khớp sẽ không thể tiếp tục dựa vào các thuộc tính này.

Trong các nhánh còn hỗ trợ thuộc tính, cấu hình tương thích có thể viết rõ:

```xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    rejectIllegalHeader="true"
    allowHostHeaderMismatch="false" />
```

Khi nâng lên Tomcat 11, xóa hai thuộc tính đã bị loại bỏ. Nếu request bị từ chối, kiểm tra header do client, load balancer hoặc reverse proxy tạo ra. Sửa nguồn phát sinh header sai định dạng và bảo đảm Host header nhất quán giữa request line, proxy và Tomcat. Không dựa vào việc nới lỏng parser để bù cho cấu hình proxy sai.

### 6. APR Connector: thành phần cũ bị loại bỏ trong Tomcat 10.1

APR Connector đã bị đánh dấu deprecated trong Tomcat 10.0 và bị loại bỏ từ Tomcat 10.1.0-M5. Nếu `server.xml` vẫn khai báo protocol handler APR, cấu hình đó cần được chuyển đổi. Tomcat 10.1 sử dụng các connector Java như NIO hoặc NIO2; khả năng dùng OpenSSL qua Tomcat Native cần được cấu hình và kiểm tra theo cơ chế SSL hiện hành.

Ví dụ khai báo rõ HTTP NIO Connector:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8080"
    connectionTimeout="20000" />
```

Đây chỉ là ví dụ cho HTTP Connector; khi chuyển TLS, phải đối chiếu cấu hình `SSLHostConfig`, certificate, protocol/cipher và SSL implementation với tài liệu của phiên bản đích. Đừng giả định rằng đổi tên protocol handler sẽ giữ nguyên mọi hành vi TLS, hiệu năng hoặc cách nạp thư viện native. Từ Tomcat 10.1.51, Tomcat Native 1.3.x cần tối thiểu 1.3.4 và nhánh 2.0.x cần tối thiểu 2.0.12.

### 7. Cache header: `Expires` không còn được tự thêm trong một trường hợp

Từ Tomcat 9.0.51 và Tomcat 10.1.0-M3, khi Tomcat thêm `Cache-Control: private` do cấu hình transport guarantee `CONFIDENTIAL`, Tomcat không còn tự thêm header `Expires` như trước. Ứng dụng từng dựa vào header `Expires` cũ để kiểm soát cache có thể thấy hành vi trình duyệt hoặc proxy thay đổi sau nâng cấp.

Nếu chính sách của ứng dụng yêu cầu cấm lưu cache, hãy cấu hình header rõ ràng tại ứng dụng hoặc filter:

```java
response.setHeader("Cache-Control", "private, no-store");
response.setDateHeader("Expires", 0);
```

Chọn chính sách `no-store`, `no-cache` hoặc `private` theo yêu cầu bảo mật và khả năng cache của hệ thống. Kiểm tra response thực tế qua cả HTTP và HTTPS, đặc biệt khi TLS kết thúc tại reverse proxy và Tomcat nhận request nội bộ qua HTTP.

## Những thay đổi ở ranh giới phiên bản lớn

Một số khác biệt không phải là đổi tên thuộc tính trong `server.xml`, nhưng thường xuất hiện cùng đợt nâng cấp và có thể khiến cấu hình cũ không còn phù hợp:

- **Tomcat 9 lên Tomcat 10:** API chính chuyển từ package `javax.*` sang `jakarta.*`. Đây là thay đổi tương thích của ứng dụng và thư viện, không thể khắc phục chỉ bằng cách sửa thuộc tính Connector. Cần biên dịch hoặc chuyển đổi ứng dụng và kiểm tra toàn bộ dependency.
- **Tomcat 10.0 lên 10.1:** yêu cầu Java tăng lên 11. Các tùy chọn của `JreMemoryLeakPreventionListener` liên quan đến những memory leak không còn tồn tại trên Java 11 trở lên đã bị loại bỏ. APR Connector cũng không còn trong 10.1.
- **Tomcat 10.1 lên Tomcat 11:** yêu cầu Java tăng lên 17; hỗ trợ chạy dưới Java SecurityManager bị loại bỏ. Các API và thành phần đã deprecated trong 10.1 có thể bị xóa ở 11, do đó cần tìm các cấu hình listener, filter và component tùy chỉnh đang dùng API cũ.

Đừng gộp các khác biệt này vào một thay đổi cấu hình duy nhất. Tách việc nâng Java, chuyển API Jakarta, thay connector và cập nhật tham số thành các mục kiểm thử riêng để khi có lỗi có thể xác định nguyên nhân.

## Kịch bản thực hành: nâng một instance Tomcat 9 lên bản vá mới

Giả sử instance hiện tại chạy Tomcat 9.0.73, có `CATALINA_BASE` riêng, dùng HTTP Connector, AJP kết nối với web server nội bộ và một ứng dụng nhận form chứa nhiều trường động.

**Bước 1: thu thập cấu hình đang chạy.** Lưu bản sao `server.xml`, `context.xml`, các file Context riêng, `web.xml` và tham số JVM. Ghi lại các Connector, địa chỉ bind, port, giới hạn request, AJP secret, TLS certificate và các header do proxy gửi. Ghi nhận giá trị thực tế của `maxParameterCount`, kể cả khi thuộc tính đang bị bỏ trống.

**Bước 2: đối chiếu release notes.** Với đích từ Tomcat 9.0.74 trở đi, kiểm tra việc giảm mặc định `maxParameterCount` xuống 1.000. Với AJP từ 9.0.31, kiểm tra `requiredSecret`, `secret`, `secretRequired`, địa chỉ bind và request attribute. Đọc diff của `conf` giữa đúng hai phiên bản đang dùng.

**Bước 3: chỉnh cấu hình có căn cứ.** Đổi `requiredSecret` thành `secret`, đặt rõ `address` cho AJP, xác định pattern cho request attribute nếu cần. Đặt `maxParameterCount` theo số trường tối đa hợp lệ đã đo. Giữ giới hạn header ở mức cần thiết và tách request/response khi có lý do vận hành cụ thể.

**Bước 4: kiểm thử chức năng và bảo mật.** Gửi request AJP qua đúng web server, xác nhận secret khớp và request attribute được cho phép. Gửi form có số lượng tham số dưới ngưỡng, đúng ngưỡng và vượt ngưỡng. Kiểm tra URL có ký tự UTF-8, header lớn, cookie, upload bị hủy, redirect và response cache-control. Xác nhận request không hợp lệ bị từ chối đúng như chính sách.

**Bước 5: triển khai canary và theo dõi.** Đưa một instance vào phục vụ trước, theo dõi HTTP 400/403, lỗi parse tham số, số request bị từ chối, heap, thread pool và log Connector. So sánh với baseline trước nâng cấp. Chỉ mở rộng rollout khi các chỉ số và luồng nghiệp vụ quan trọng ổn định.

**Bước 6: chuẩn bị rollback.** Giữ nguyên gói Tomcat cũ, Java tương ứng, cấu hình cũ và cách khôi phục artifact ứng dụng. Không lấy cấu hình đã chuyển đổi ngược sang phiên bản cũ nếu có thuộc tính mà phiên bản cũ không hiểu. Rollback phải khôi phục đồng bộ runtime, cấu hình và ứng dụng về một tổ hợp đã biết là hoạt động.

## Checklist nghiệm thu

- [ ] Đã ghi lại phiên bản Tomcat, Java, native library và protocol handler ở nguồn và đích.
- [ ] Đã so sánh cấu hình mẫu của hai bản phát hành và đọc migration guide của từng nhánh liên quan.
- [ ] Đã nhận diện thuộc tính deprecated, alias, đổi mặc định, đổi ngữ nghĩa và bị loại bỏ.
- [ ] Đã phân biệt giá trị khai báo tường minh với giá trị mặc định được kế thừa.
- [ ] Đã kiểm tra địa chỉ bind, secret, request attribute và firewall cho AJP.
- [ ] Đã kiểm thử số lượng tham số, kích thước header, URI encoding và request vượt giới hạn.
- [ ] Đã kiểm tra TLS, certificate, cookie, session và cache header qua đúng proxy path.
- [ ] Đã đọc log khởi động và xác nhận không còn cảnh báo cấu hình không được nhận diện hoặc component không khởi tạo.
- [ ] Đã chạy canary, so sánh metric và chuẩn bị rollback runtime/configuration đồng bộ.

## Tài liệu tham khảo

- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — nguyên tắc nâng cấp giữa nhánh lớn và danh sách migration guide theo phiên bản.
- [Tomcat 8.0 Migration Guide](https://tomcat.apache.org/migration-8.html) — thay đổi mặc định `URIEncoding` và connector BIO/NIO.
- [Tomcat 9.0 Migration Guide](https://tomcat.apache.org/migration-9) — thay đổi AJP và `maxParameterCount` trong nhánh 9.0.x.
- [Tomcat 10.1 Migration Guide](https://tomcat.apache.org/migration-10.1.html) — yêu cầu Java 11, APR Connector, `maxParameterCount` và thay đổi trong nhánh 10.1.x.
- [Tomcat 11.0 Migration Guide](https://tomcat.apache.org/migration-11.0.html) — yêu cầu Java 17, loại bỏ `FailedRequestFilter` và thay đổi tương thích của Servlet API.
- [HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html) — giới hạn header và các thuộc tính HTTP Connector.
- [AJP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html) — `secret`, `secretRequired` và `allowedRequestAttributesPattern`.
- [Tomcat 9 Changelog](https://tomcat.apache.org/tomcat-9.0-doc/changelog.html) và [Tomcat 11 Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html) — thay đổi cụ thể theo từng bản phát hành.
