# Bảo vệ AJP bằng giới hạn mạng, xác thực và thuộc tính cho phép

## 1. AJP là gì và vì sao cần bảo vệ riêng?

AJP (*Apache JServ Protocol*) là giao thức nhị phân để web server hoặc reverse proxy chuyển request đến Tomcat. Một kiến trúc thường gặp là Apache HTTP Server nhận kết nối từ Internet, xử lý TLS và nội dung tĩnh, sau đó chuyển request động qua AJP đến Tomcat.

Trong Tomcat, AJP được cung cấp bởi AJP Connector, thường dùng giao thức `AJP/1.3` và cổng mặc định `8009`. Connector này là một điểm truy cập vào container: request đi qua AJP vẫn có thể được định tuyến đến Engine, Host, Context và Servlet như request HTTP thông thường. Vì vậy, bất kỳ máy nào truy cập được cổng AJP đều cần được xem là một thành phần có khả năng gửi request đến ứng dụng.

AJP thường được triển khai trên mạng backend tin cậy. Giao thức không tự cung cấp lớp mã hóa TLS cho kết nối; shared secret giúp xác thực request từ proxy nhưng không mã hóa dữ liệu trên đường truyền. Nếu AJP đi qua mạng không tin cậy, cần bảo vệ bằng VPN hoặc tunnel được mã hóa, hoặc cân nhắc dùng HTTP/HTTPS giữa proxy và Tomcat.

Một AJP Connector bị phơi ra mạng công cộng hoặc mạng nội bộ quá rộng có thể làm lộ bề mặt tấn công lớn. Lịch sử Tomcat từng có lỗ hổng Ghostcat (CVE-2020-1938), trong đó cấu hình AJP không an toàn trên các phiên bản bị ảnh hưởng có thể dẫn đến đọc file hoặc xử lý file include trái phép. Sự cố này là lý do quan trọng để cập nhật Tomcat, giới hạn AJP theo mạng và kiểm soát các thuộc tính request được proxy chuyển tiếp.

## 2. Xác định có thực sự cần AJP không

Trước khi bật Connector, hãy xác định reverse proxy đang sử dụng giao thức backend nào. Nginx, HAProxy, ingress controller hoặc Apache HTTP Server có thể chuyển request bằng HTTP/1.1 hoặc HTTPS đến Tomcat. AJP chỉ nên được giữ khi hệ thống có nhu cầu tương thích hoặc lợi ích vận hành cụ thể.

Nếu không có proxy hoặc ứng dụng nào cần AJP, hãy xóa hoặc comment AJP Connector khỏi `server.xml`, sau đó restart Tomcat và xác minh cổng AJP không còn listen. Việc tắt một giao thức không sử dụng giúp giảm số điểm truy cập và tránh cấu hình mặc định bị bỏ quên.

Nếu cần AJP, hãy xác định rõ:

- Máy hoặc nhóm máy proxy nào được phép kết nối.
- Địa chỉ IP/interface riêng mà Tomcat sẽ bind.
- Shared secret được quản lý và luân chuyển như thế nào.
- Những request attribute nào proxy thực sự cần chuyển tiếp.
- Ai chịu trách nhiệm TLS ở chặng client–proxy và proxy–Tomcat.
- Cách giám sát, thu hồi quyền truy cập và xử lý khi proxy bị thay thế.

## 3. Giới hạn địa chỉ bind của AJP Connector

Không nên để AJP lắng nghe trên mọi interface nếu chỉ có một reverse proxy cần truy cập. Có thể bind vào loopback khi proxy chạy cùng máy, hoặc bind vào IP private dành riêng cho backend khi proxy ở máy khác.

Ví dụ proxy và Tomcat cùng máy:

```xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true" />
```

Nếu proxy ở máy riêng, ví dụ proxy có IP `10.20.0.5` và Tomcat có IP backend `10.20.0.10`, có thể bind Connector vào IP backend:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true" />
```

`address` giới hạn interface mà Connector mở socket. Đây là lớp bảo vệ đầu tiên, nhưng không thay thế firewall. Chỉ bind vào IP private không bảo đảm mọi máy trong subnet đều đáng tin cậy; cần tiếp tục giới hạn IP nguồn ở host firewall, firewall mạng hoặc security group.

Các bản Tomcat sau những cập nhật bảo mật năm 2020 đã thay đổi một số mặc định AJP, bao gồm xu hướng bind loopback và yêu cầu cấu hình secret. Không dựa vào mặc định vì hành vi có thể khác giữa phiên bản hoặc bản phân phối. Hãy khai báo `address`, `secret` và chính sách request attributes rõ ràng trong cấu hình đang triển khai.

## 4. Giới hạn nguồn truy cập bằng firewall

Firewall nên chỉ cho phép proxy hợp lệ truy cập TCP/8009. Ví dụ với UFW trên máy Tomcat:

```bash
sudo ufw allow from 10.20.0.5 to 10.20.0.10 port 8009 proto tcp
sudo ufw status numbered
```

Nếu proxy chạy cùng máy và Connector chỉ bind `127.0.0.1`, không cần mở cổng AJP trên interface mạng ngoài. Nếu dùng firewall ở cloud hoặc data center, tạo rule tương đương: nguồn là IP/subnet proxy được duyệt, đích là IP backend Tomcat, giao thức TCP, cổng đích 8009.

Không dùng rule cho phép toàn bộ subnet nếu chỉ có một hoặc vài proxy cần truy cập. Nếu proxy có nhiều node hoặc địa chỉ thay đổi theo autoscaling, quản lý danh sách nguồn bằng security group hoặc nhóm mạng có chủ sở hữu rõ ràng. Khi thay proxy, cập nhật ACL đồng bộ với quá trình chuyển đổi và thu hồi rule của node cũ sau khi xác nhận không còn traffic.

Trên Windows Firewall, tạo inbound rule chỉ cho phép TCP/8009 từ địa chỉ IP của proxy. Kiểm tra cả Windows Firewall trên máy Tomcat và firewall mạng ở giữa. Một lớp firewall cấu hình đúng không bù được cho lớp khác đang mở rộng quá mức.

## 5. Dùng shared secret để xác thực proxy

Thuộc tính `secret` cấu hình một shared secret cho AJP Connector. Proxy phải gửi đúng secret trong request AJP; Tomcat từ chối request nếu secret không khớp. Secret cần có độ ngẫu nhiên cao, đủ dài, khác nhau giữa các môi trường và được lưu như thông tin xác thực nhạy cảm.

Có thể tạo secret ngẫu nhiên bằng OpenSSL:

```bash
openssl rand -hex 32
```

Không dùng chuỗi dễ đoán như `tomcat`, `password`, tên ứng dụng hoặc secret mặc định dùng chung cho mọi máy chủ. Không commit secret thật vào Git, ticket, tài liệu hướng dẫn hoặc log. Hạn chế quyền đọc file chứa secret và chỉ cấp cho tài khoản vận hành Tomcat cùng proxy cần sử dụng.

Hai thuộc tính `secret` và `secretRequired` có vai trò khác nhau:

| Thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `secret` | Giá trị shared secret mà request AJP phải cung cấp khi Connector được cấu hình secret. | Đây là giá trị dùng để kiểm tra request đến. |
| `secretRequired` | Quyết định Connector có được phép khởi động khi chưa cấu hình `secret` hay không. | `true` buộc phải khai báo secret khi khởi động; tự nó không phải công tắc xác thực request. |

Trong cấu hình production, giữ `secretRequired="true"` và đặt `secret` thực tế. Nếu đặt `secretRequired="false"` nhưng không cấu hình `secret`, Connector có thể khởi động mà không có shared secret; đây không phải cách bật xác thực. Chỉ cân nhắc chế độ không secret trong môi trường cô lập đặc biệt đã có lớp kiểm soát khác và được đánh giá rõ ràng.

Secret phải giống nhau ở hai đầu kết nối nhưng không nên xuất hiện trong file cấu hình dùng chung không bảo vệ. Với Apache mod_jk, worker có thể nhận secret qua thuộc tính `worker.<name>.secret` trong `workers.properties`. Ví dụ:

```properties
worker.list=tomcatA

worker.tomcatA.type=ajp13
worker.tomcatA.host=10.20.0.10
worker.tomcatA.port=8009
worker.tomcatA.secret=REPLACE_WITH_THE_SAME_RANDOM_SECRET
```

Đây là ví dụ cho mod_jk; nếu dùng mod_proxy_ajp hoặc proxy khác, hãy cấu hình cơ chế gửi secret theo đúng phiên bản module đang chạy. Không giả định mọi reverse proxy hỗ trợ cùng cú pháp hoặc cùng cách lưu secret.

## 6. Thuộc tính allowedRequestAttributesPattern

AJP có thể chuyển các request attribute từ web server đến Tomcat. Những attribute này khác với HTTP header, query parameter và cookie. Nếu không kiểm soát, proxy có thể gửi các tên attribute không nằm trong dự kiến của ứng dụng hoặc container.

`allowedRequestAttributesPattern` là biểu thức chính quy xác định tên request attribute mà AJP Connector chấp nhận. Nếu không cấu hình pattern, các request attribute được chuyển qua AJP không được cho phép theo mặc định của các phiên bản có cơ chế bảo vệ này. Khi cần attribute cụ thể, chỉ thêm đúng tên đã được xác nhận.

Ví dụ cho phép một số attribute thường được dùng để truyền thông tin cổng client và thông tin TLS từ proxy:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true"
    allowedRequestAttributesPattern="AJP_REMOTE_PORT|AJP_LOCAL_ADDR|AJP_SSL_PROTOCOL|AJP_SSL_CIPHER" />
```

Pattern trên chỉ là ví dụ. Tên attribute thực tế phụ thuộc web server/module và cấu hình tích hợp. Hãy ghi nhận request attribute nào proxy gửi, ứng dụng nào đọc và lý do cần thiết trước khi thêm vào danh sách. Không dùng pattern rộng như `.*` chỉ để làm cho request hết lỗi; cách đó vô hiệu hóa lợi ích của allowlist.

Thuộc tính này kiểm soát **tên request attribute qua AJP**. Nó không phải allowlist cho địa chỉ IP, không lọc HTTP header, không lọc URL và không thay thế xác thực shared secret. Ba lớp này giải quyết các rủi ro khác nhau:

- Firewall và `address`: máy nào có thể mở kết nối đến Connector.
- `secret`: request AJP có cung cấp thông tin xác thực đúng không.
- `allowedRequestAttributesPattern`: request được phép mang theo những attribute nào.

Nếu ứng dụng hoặc proxy cần một attribute tùy chỉnh, hãy chọn pattern khớp chính xác tên đó. Tránh biểu thức quá rộng; kiểm tra cách Java regular expression được áp dụng trên phiên bản Tomcat đang chạy và thử với cả tên hợp lệ lẫn tên cần bị từ chối.

## 7. Các thuộc tính AJP khác cần xem xét

Ngoài các thuộc tính bảo vệ chính, một số cấu hình Connector có ảnh hưởng đến bề mặt truy cập và cách request được xử lý:

| Thuộc tính | Tác dụng | Khuyến nghị |
|---|---|---|
| `address` | Địa chỉ local mà AJP Connector bind. | Khai báo loopback hoặc IP backend cụ thể. |
| `port` | Cổng TCP AJP. | Chọn cổng riêng và không mở công khai. |
| `secret` | Shared secret để xác thực request AJP. | Dùng secret ngẫu nhiên, bảo vệ và luân chuyển có kế hoạch. |
| `secretRequired` | Buộc cấu hình secret trước khi Connector khởi động. | Giữ `true` trong triển khai thông thường. |
| `allowedRequestAttributesPattern` | Allowlist tên request attribute được chuyển qua AJP. | Chỉ cho phép các tên thực sự cần thiết. |
| `tomcatAuthentication` | Quyết định Tomcat có thực hiện container authentication hay sử dụng thông tin người dùng do web server chuyển đến. | Chỉ tắt khi đã thiết kế và tin cậy cơ chế xác thực tại proxy. |
| `packetSize` | Kích thước packet AJP tối đa. | Chỉ tăng khi có nhu cầu đã đo; cấu hình tương thích với proxy. |
| `maxConnections` | Giới hạn số kết nối đồng thời mà endpoint quản lý. | Đặt theo capacity và số proxy node. |
| `connectionTimeout` | Thời gian chờ dữ liệu kết nối theo cơ chế Connector. | Đặt phù hợp với proxy và timeout backend. |

`tomcatAuthentication="false"` có thể khiến Tomcat tin cậy remote user do web server chuyển qua AJP. Chỉ dùng khi AJP Connector đã được giới hạn chặt vào proxy đáng tin cậy, proxy xác thực người dùng đúng cách và không cho client bên ngoài tự ghi đè thông tin user. Nếu không có nhu cầu ủy quyền xác thực, giữ mặc định để Tomcat tự thực hiện authentication theo cấu hình ứng dụng.

Không tăng `packetSize` để xử lý một lỗi chưa rõ nguyên nhân. Nếu cần truyền chứng thư client hoặc dữ liệu TLS lớn qua AJP, xác minh giới hạn ở cả proxy và Tomcat rồi đặt cùng giá trị theo tài liệu tương ứng. Packet lớn hơn làm tăng lượng dữ liệu mỗi request và không thay thế kiểm soát attribute.

## 8. TLS và ranh giới tin cậy giữa proxy với Tomcat

Trong kiến trúc AJP truyền thống, client kết nối HTTPS đến Apache HTTP Server; Apache giải mã TLS rồi chuyển request qua AJP đến Tomcat. Khi đó AJP backend thường là plaintext. Shared secret không mã hóa URL, header, cookie, body hay dữ liệu ứng dụng trên mạng backend.

Nếu backend chỉ nằm trên loopback hoặc mạng private được kiểm soát, plaintext có thể phù hợp với mô hình đe dọa đã đánh giá. Nếu lưu lượng đi qua mạng dùng chung hoặc vùng mạng không tin cậy, hãy dùng VPN/tunnel mã hóa, bảo vệ mạng chuyên dụng hoặc chuyển sang HTTPS backend. Không xem việc đặt secret là tương đương với TLS.

Khi proxy kết thúc TLS, Tomcat cần nhận được thông tin scheme/secure và thông tin client phù hợp nếu ứng dụng tạo URL tuyệt đối, redirect hoặc cookie bảo mật. Cần cấu hình proxy và Connector nhất quán, chỉ tin các thông tin chuyển tiếp từ proxy được phép. Nếu client có thể kết nối trực tiếp vào AJP hoặc backend HTTP, họ có thể giả mạo một số thông tin mà ứng dụng tưởng là do proxy cung cấp.

## 9. Cấu hình mẫu theo nguyên tắc least privilege

Ví dụ một proxy duy nhất ở `10.20.0.5` chuyển request đến Tomcat tại `10.20.0.10`. Tomcat chỉ mở AJP trên địa chỉ backend, yêu cầu secret và chỉ chấp nhận bốn request attribute đã xác nhận:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true"
    allowedRequestAttributesPattern="AJP_REMOTE_PORT|AJP_LOCAL_ADDR|AJP_SSL_PROTOCOL|AJP_SSL_CIPHER"
    maxConnections="200"
    connectionTimeout="20000" />
```

Trên firewall của Tomcat, chỉ cho phép nguồn `10.20.0.5` đến TCP/8009. Trên proxy, cấu hình backend trỏ đến `10.20.0.10:8009` và gửi cùng shared secret. Mọi request đi đến Tomcat phải qua proxy đã được quản lý.

Các địa chỉ, giới hạn kết nối và attribute trong ví dụ chỉ mang tính minh họa. Trong môi trường nhiều proxy node, bổ sung đúng các IP backend source đã được duyệt. Nếu không cần `AJP_REMOTE_PORT` hoặc các attribute TLS, hãy bỏ chúng khỏi pattern. Không sao chép cấu hình ví dụ vào production mà chưa xác minh danh sách attribute thực tế.

## 10. Triển khai và luân chuyển secret an toàn

Secret AJP là thông tin xác thực dùng chung giữa Tomcat và proxy. Quy trình quản lý nên có chủ sở hữu, nơi lưu trữ và lịch luân chuyển rõ ràng:

1. Tạo secret ngẫu nhiên cho từng môi trường hoặc cụm backend.
2. Lưu secret trong secret manager hoặc kho cấu hình được mã hóa và giới hạn quyền đọc.
3. Cấp secret cho Tomcat và proxy qua cơ chế triển khai an toàn; tránh đưa vào log hoặc command line công khai.
4. Kiểm tra quyền file cấu hình, backup và quyền truy cập của tài khoản chạy service.
5. Khi luân chuyển, lập kế hoạch cập nhật hai đầu có kiểm soát để tránh proxy gửi secret mới trong khi Tomcat vẫn dùng secret cũ.
6. Xác nhận kết nối thành công bằng log và metric, sau đó thu hồi secret cũ khỏi kho lưu trữ và cấu hình không còn dùng.

Nếu hệ thống không hỗ trợ giai đoạn chấp nhận hai secret đồng thời, việc đổi secret cần một cửa sổ triển khai phối hợp hoặc cập nhật đồng thời theo cơ chế được hỗ trợ. Không ghi secret mới vào chat, issue công khai hoặc commit để tiện đồng bộ.

## 11. Kiểm tra cấu hình AJP sau khi triển khai

Kiểm tra theo từng lớp thay vì chỉ thử mở trang web:

**Kiểm tra socket và địa chỉ bind**

```bash
ss -ltnp | grep ':8009'
```

Xác nhận tiến trình Java chỉ listen trên địa chỉ dự kiến, ví dụ `127.0.0.1:8009` hoặc `10.20.0.10:8009`, không phải `0.0.0.0:8009` hay địa chỉ public ngoài ý muốn.

**Kiểm tra firewall**

Từ máy proxy, xác nhận có thể kết nối đến IP/cổng backend. Từ một máy không được cấp quyền, xác nhận kết nối bị từ chối hoặc timeout theo chính sách mạng. Chỉ thực hiện thử nghiệm từ các máy được phép quản trị.

**Kiểm tra secret và request attribute**

Gửi request qua proxy đã cấu hình secret và xác nhận Tomcat xử lý đúng. Sau đó kiểm tra log khi proxy dùng secret sai hoặc gửi một attribute không nằm trong allowlist; request cần bị từ chối và log phải đủ thông tin để điều tra mà không ghi lộ secret.

**Kiểm tra đường đi thực tế**

Truy cập ứng dụng qua URL public của proxy, kiểm tra access log ở proxy và Tomcat, xác nhận Host, scheme, client address và thông tin xác thực được truyền đúng. Đảm bảo không có đường truy cập trực tiếp ngoài dự kiến đến AJP hoặc HTTP backend.

## 12. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động AJP Connector | `secretRequired=true` nhưng thiếu `secret`, địa chỉ bind không tồn tại hoặc cổng đã bị chiếm. | Kiểm tra log startup, secret injection, IP bind và tiến trình đang dùng cổng. |
| Proxy kết nối AJP nhưng Tomcat từ chối request | Secret không khớp hoặc proxy không gửi secret theo cú pháp đúng. | Đối chiếu cấu hình hai đầu, phiên bản module và log Connector; không in secret ra log. |
| Request bị từ chối khi truyền SSL attribute | Tên attribute chưa được cho phép bởi `allowedRequestAttributesPattern`. | Xác định tên chính xác proxy gửi và bổ sung riêng tên cần thiết. |
| Proxy không kết nối được đến cổng 8009 | Connector bind sai IP, firewall chặn, route hoặc port sai. | Kiểm tra socket trên Tomcat, ACL nguồn và kết nối từ proxy. |
| AJP hoạt động ở staging nhưng lỗi ở production | Khác phiên bản Tomcat/proxy, secret, IP source hoặc allowlist attribute. | So sánh cấu hình đã triển khai và log hai môi trường. |
| Ứng dụng nhận sai scheme hoặc thông tin người dùng | Proxy không truyền đúng thuộc tính, `tomcatAuthentication` đặt không phù hợp hoặc backend bị truy cập trực tiếp. | Kiểm tra trust boundary, cấu hình xác thực và header/attribute do proxy tạo. |
| AJP port xuất hiện trên public interface | Connector bind mọi interface hoặc cấu hình mặc định phiên bản cũ. | Bind vào loopback/private IP, áp dụng firewall và kiểm tra lại socket. |

Khi có lỗi, không giải quyết bằng cách bỏ secret, đặt `allowedRequestAttributesPattern=".*"` hoặc mở firewall cho toàn mạng. Hãy xác định chính xác lớp đang từ chối: kết nối TCP, shared secret, request attribute hay định tuyến ứng dụng.

## 13. Checklist bảo vệ AJP trong production

- Xác nhận AJP thực sự cần thiết; tắt Connector nếu không sử dụng.
- Cập nhật Tomcat lên bản vá bảo mật còn được hỗ trợ.
- Bind Connector vào loopback hoặc IP private cụ thể bằng `address`.
- Chỉ cho phép IP proxy đã được duyệt truy cập TCP/8009 qua firewall/security group.
- Cấu hình `secret` ngẫu nhiên, duy nhất theo môi trường và giữ `secretRequired="true"`.
- Cấu hình secret tương ứng ở module proxy và bảo vệ file chứa credential.
- Đặt `allowedRequestAttributesPattern` theo allowlist tối thiểu; tránh `.*`.
- Chỉ tắt `tomcatAuthentication` khi đã xác minh proxy là điểm xác thực đáng tin cậy.
- Không xem shared secret là mã hóa; bảo vệ đường truyền backend bằng mạng private hoặc tunnel/TLS khi cần.
- Giám sát lỗi kết nối, lỗi secret, request bị từ chối và thay đổi cấu hình Connector.
- Thử nghiệm cả trường hợp hợp lệ và trường hợp bị từ chối trước khi đưa vào production.
- Có quy trình luân chuyển secret và thu hồi quyền truy cập của proxy cũ.

AJP chỉ nên được mở cho reverse proxy được tin cậy và có nhu cầu thực sự. Kết hợp bind address, firewall, shared secret và allowlist request attribute giúp giảm bề mặt tấn công theo từng lớp; cập nhật Tomcat, bảo vệ đường truyền và giám sát cấu hình giúp duy trì ranh giới tin cậy đó trong vận hành production.
