# Giảm ứng dụng mặc định và bề mặt quản trị

Một máy chủ Apache Tomcat có thể đã cấu hình TLS đúng, cập nhật Java và chạy ứng dụng web ổn định nhưng vẫn mở ra những đường truy cập không cần thiết: trang ví dụ, tài liệu đi kèm, Tomcat Manager, Host Manager, cổng AJP, cổng shutdown hoặc JMX từ xa. Những thành phần này không nhất thiết có lỗ hổng, nhưng **mỗi ứng dụng, endpoint, tài khoản và cổng mạng còn hoạt động đều tăng bề mặt cần bảo vệ**.

Mục tiêu của *server hardening* không phải xóa càng nhiều file càng tốt. Mục tiêu là xác định chính xác thành phần phục vụ nghiệp vụ, loại bỏ hoặc cô lập thành phần không cần thiết, áp dụng quyền tối thiểu cho phần còn lại và **kiểm chứng từ bên ngoài lẫn bên trong** rằng bề mặt quản trị không bị lộ. Bài học tập trung vào các ứng dụng mặc định và đường quản trị của Tomcat; những bước như vá phiên bản, bảo vệ TLS và an toàn mã ứng dụng vẫn là những lớp phòng vệ bổ sung.

## 1. Hiểu đúng "bề mặt tấn công" của Tomcat

Bề mặt tấn công (*attack surface*) là tập hợp đường vào mà một tác nhân có thể tương tác với hệ thống. Với Tomcat, có thể chia thành bốn nhóm:

| Nhóm | Ví dụ | Rủi ro nếu không cần nhưng vẫn bật |
|---|---|---|
| Ứng dụng web | `/examples`, `/docs`, ứng dụng chào mừng ở `/`, ứng dụng thử nghiệm | Lộ thông tin runtime, tăng số chức năng phải cập nhật và giám sát |
| Ứng dụng quản trị | `/manager`, `/host-manager` | Quản lý deployment/virtual host có thể bị lạm dụng nếu mất tài khoản hoặc cấu hình ACL sai |
| Cổng và giao thức quản trị/hạ tầng | AJP, shutdown listener, JMX remote | Tạo thêm đường vào ngoài HTTP/HTTPS được kiểm soát |
| Tài khoản, quyền và metadata | User/role quản trị, Realm, Context descriptor, file cấu hình | Quyền vượt nhu cầu, rò rỉ secret hoặc thay đổi ứng dụng trái phép |

Để hardening có hiệu quả, cần trả lời:

1. Những ứng dụng và cổng nào **thực sự** đang hoạt động?
2. Ai có thể truy cập chúng từ bên ngoài và từ mạng nội bộ?
3. Chức năng nào cần cho vận hành production?
4. Nếu bỏ chức năng đó, quy trình thay thế là gì?
5. Bằng chứng nào xác nhận việc loại bỏ hoặc hạn chế đã có hiệu lực?

Chỉ xóa một thư mục trong `webapps` nhưng vẫn còn Context descriptor trỏ tới ứng dụng ở nơi khác không phải là kết quả kiểm chứng đầy đủ.

## 2. Các ứng dụng thường đi kèm bản phân phối Tomcat

Tùy phiên bản và cách đóng gói, bản phân phối Tomcat có thể bao gồm một số ứng dụng mẫu. Không nên giả định mọi hệ thống đều có đủ các ứng dụng sau.

| Context path thường gặp | Ứng dụng | Đánh giá đối với production |
|---|---|---|
| `/` | Trang ROOT mặc định hoặc một ứng dụng nghiệp vụ thực sự | Xác định rõ chủ sở hữu; bỏ trang chào mừng nếu không phục vụ nghiệp vụ |
| `/docs` | Tài liệu Tomcat | Thường không cần công khai trên server ứng dụng |
| `/examples` | Ví dụ Servlet/JSP/WebSocket và chức năng trình diễn | Thường nên loại khỏi artifact production |
| `/manager` | Tomcat Manager | Chỉ giữ khi có nhu cầu quản trị được xác minh, áp dụng kiểm soát mạnh |
| `/host-manager` | Tomcat Host Manager | Chỉ giữ khi thực sự cần quản trị Host từ xa |
| Các ứng dụng tự thêm như `/test` hoặc `/debug` | Test endpoint, công cụ nội bộ | Kiểm tra như ứng dụng nghiệp vụ; không mặc nhiên tin vì không thuộc stock Tomcat |

**ROOT không luôn là ứng dụng mặc định.** Trong nhiều hệ thống, `ROOT.war` chính là sản phẩm cần phục vụ tại đường dẫn `/`. Không xóa một ứng dụng ROOT đang chạy nghiệp vụ chỉ vì tên của nó trùng tên ứng dụng chào mừng Tomcat.

Không có một "mật khẩu Manager mặc định" phổ quát mà mọi bản Tomcat mới đều bật. Hệ thống có thể không có tài khoản quản trị nào được cấu hình. Tuy vậy, vẫn phải rà soát mọi nguồn tài khoản/Realm mà instance thực tế sử dụng.

## 3. Phân biệt "file tồn tại" với "Context đang được deploy"

Các thuật ngữ vận hành cần phân biệt:

- `appBase`: nơi một Catalina Host tìm WAR và thư mục ứng dụng, có thể không phải `webapps` mặc định.
- `docBase`: WAR hoặc thư mục nội dung thực tế mà một Context sử dụng.
- `Context descriptor`: file XML có thể xác định ứng dụng, thường dưới `CATALINA_BASE/conf/<Engine>/<Host>/`.
- `deployOnStartup`: chính sách triển khai ứng dụng khi Host khởi động.
- `autoDeploy`: chính sách phát hiện thay đổi khi server đang chạy.
- `unpackWARs`: chính sách giải nén WAR hay phục vụ từ archive.

Ví dụ một Context có thể được khai báo bằng `orders.xml` bên ngoài `appBase` và tham chiếu một WAR khác qua `docBase`. Khi đó chỉ liệt kê file trong `webapps` sẽ không phản ánh toàn bộ ứng dụng đã deploy.

Một số bản triển khai còn dùng nhiều Host, mỗi Host có `appBase` khác nhau, hoặc dùng container image có bản phân phối tối giản. **Hãy lấy trạng thái thực từ đúng instance**, đừng suy luận chỉ dựa vào tên thư mục.

## 4. Kiểm kê trước khi thay đổi

Trước khi loại bỏ một ứng dụng, lập bảng kiểm kê tối thiểu:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Instance | `CATALINA_HOME` và `CATALINA_BASE` nào đang chạy? |
| Host | Engine/Host nào phục vụ domain, có Alias không? |
| Context | Context path nào thực sự được deploy? |
| Artifact | WAR, exploded directory hay `docBase` ngoài `appBase`? |
| Owner | Đội nào chịu trách nhiệm cho ứng dụng? |
| Nhu cầu | Có request, batch job, quy trình vận hành nào phụ thuộc? |
| Public exposure | DNS, reverse proxy, firewall và LB route ra sao? |
| Quyền quản trị | Ai được phép deploy, undeploy hoặc thay cấu hình? |
| Phương án thay thế | Nếu loại bỏ Manager, CI/CD sẽ deploy bằng cách nào? |

Có thể kiểm tra cấu hình instance trên Linux bằng lệnh đọc thông tin:

~~~bash
# Chạy trong đúng môi trường được phép quản trị.
printf 'CATALINA_HOME=%s\n' "$CATALINA_HOME"
printf 'CATALINA_BASE=%s\n' "$CATALINA_BASE"

# Ví dụ khi appBase thực sự là "$CATALINA_BASE/webapps".
ls -la "$CATALINA_BASE/webapps"
~~~

Đường dẫn trên chỉ là ví dụ, **không** phải cách kiểm kê đủ mọi ứng dụng. Cần so sánh với các Host trong `server.xml`, Context descriptor ngoài appBase, log deploy và trạng thái runtime. Nếu Tomcat chạy dưới systemd/Windows Service, giá trị môi trường trong terminal của người vận hành có thể khác với môi trường của service.

## 5. Quyết định loại bỏ, cô lập hay giữ lại

Một baseline production thường hợp lý là:

- Loại bỏ ứng dụng trình diễn và tài liệu trên server nhận traffic công khai nếu không có nhu cầu cụ thể.
- Loại bỏ stock ROOT welcome page nếu domain chỉ cần các Context nghiệp vụ khác và không có dependency vào ROOT.
- Không cài Manager/Host Manager trên node production nếu deployment và Host được quản lý bằng pipeline/cấu hình ngoài.
- Nếu buộc phải giữ Manager, chỉ cho phép qua kênh vận hành riêng và xác thực mạnh.
- Không mở AJP, JMX remote hoặc shutdown listener khi không sử dụng.
- Hạn chế chức năng hiển thị thông tin lỗi và version không cần thiết.

Mẫu quyết định:

| Thành phần | Không có nhu cầu | Có nhu cầu thực tế |
|---|---|---|
| `examples`, `docs` | Không đưa vào image/artifact production | Tốt hơn chuyển sang môi trường tài liệu/lab riêng |
| ROOT welcome page | Bỏ trang mặc định hoặc thay bằng ứng dụng đã duyệt | Giữ ROOT nghiệp vụ; kiểm thử route và health check |
| Manager | Không deploy | Tách kênh quản trị, hạn chế mạng, role và audit |
| Host Manager | Không deploy | Chỉ mở cho admin chức năng virtual host được phê duyệt |
| AJP | Bỏ Connector | Bind private interface, firewall và secret hợp lệ |
| JMX remote | Không bật | Kênh quản lý biệt lập, authentication/TLS và firewall |
| Shutdown listener | Xem xét vô hiệu hóa | Chỉ giữ theo nhu cầu vận hành, bind local và kiểm soát |

Không phải hệ thống nào cũng nên áp dụng một cấu hình giống hệt nhau; phải tránh làm mất khả năng release, health check, rollback hoặc vận hành sự cố vì xóa nhầm thành phần.

## 6. Loại bỏ ứng dụng mặc định trong quy trình build/release

**Ưu tiên tạo một bản Tomcat/image đã tối giản trước khi deploy**, thay vì sửa thủ công từng máy production khi ứng dụng đang nhận traffic.

Quy trình an toàn:

1. Kiểm kê Context thực sự đang phục vụ nghiệp vụ.
2. Xác nhận rằng `docs`, `examples`, Manager hoặc Host Manager không có người sử dụng/automation phụ thuộc.
3. Chuẩn bị bản cài hoặc container image mới, chỉ đưa các WAR/Context thực sự được phê duyệt vào `appBase`.
4. Kiểm tra cả WAR **và** exploded directory cùng tên; không để hai bản sao với trạng thái không mong muốn.
5. Kiểm tra Context descriptor hoặc `docBase` ngoài `appBase` có thể tiếp tục deploy ứng dụng đã định bỏ.
6. Triển khai trên staging và kiểm tra endpoint nghiệp vụ, health check, deploy/rollback.
7. Rollout theo từng instance và giám sát lỗi; giữ cách rollback về bản đã kiểm chứng.
8. Đưa trạng thái tối giản thành **baseline bất biến** trong automation để các lần nâng cấp không cài lại ứng dụng mặc định.

Ví dụ kiểm tra một thư mục ứng dụng trước khi đưa vào bản cài tối giản:

~~~bash
# Ví dụ đọc danh sách, không tự xóa dữ liệu.
ls -ld "$CATALINA_BASE/webapps/docs" \
       "$CATALINA_BASE/webapps/examples" \
       "$CATALINA_BASE/webapps/manager" \
       "$CATALINA_BASE/webapps/host-manager"
~~~

Nếu một đường dẫn không tồn tại, `ls` có thể báo lỗi; điều đó không mặc định là sự cố. Nếu cần loại bỏ, thực hiện trong **build stage hoặc maintenance đã lên kế hoạch** với thao tác trên các đường dẫn đã xác minh, không dùng lệnh xóa wildcard cả cây `webapps`.

### Vì sao không xóa nóng khi autoDeploy đang bật?

Tomcat có thể phát hiện file WAR/thư mục thay đổi và bắt đầu undeploy/redeploy. Thao tác xóa từng file có thể tạo trạng thái nửa cũ nửa mới, ảnh hưởng session hoặc request đang chạy. Với production, nên thay bằng artifact/image mới qua rollout có kiểm soát hoặc dùng quy trình undeploy chính thức nếu tổ chức đã xác nhận.

Nếu cần đưa một ứng dụng ra khỏi `appBase`, bản sao lưu phải nằm **ngoài appBase** để không bị Tomcat xem như một ứng dụng mới. Không đổi tên một file WAR thành tên khác có đuôi `.war` trong appBase để gọi đó là "backup"—Tomcat có thể triển khai nó thành Context mới.

## 7. Manager và Host Manager có những chức năng gì?

**Tomcat Manager** cho phép người có quyền kiểm tra trạng thái ứng dụng và, tùy role, triển khai, dừng, reload hoặc undeploy Web Application. Các đường thường thấy:

- `/manager/html`: giao diện quản lý cho trình duyệt.
- `/manager/text`: giao diện text/API phục vụ automation.
- `/manager/jmxproxy`: chức năng JMX proxy của Manager nếu đã deploy và được cấp quyền.
- `/manager/status`: thông tin trạng thái qua chức năng tương ứng.

**Host Manager** quản lý cấu hình virtual host theo những chức năng được hỗ trợ:

- `/host-manager/html`: giao diện quản trị Host.
- `/host-manager/text`: chức năng text/API nếu được cấu hình và cấp quyền.

Nếu lộ quyền deploy/undeploy hoặc quản trị Host, hậu quả vượt xa một request thông thường: người có quyền cao có thể thay ứng dụng được chạy trong container. Do đó, không để những endpoint này trong cùng phạm vi truy cập và tài khoản với người dùng nghiệp vụ.

URL quản trị không còn truy cập được ở public proxy **không nhất thiết** nghĩa ứng dụng đã được gỡ. Phải kiểm tra cả các đường backend và những cổng/Host khác.

## 8. Các role của Manager và Host Manager

Tomcat có mô hình role phân quyền cho các chức năng quản trị. Những tên thường gặp:

| Role | Mục đích chính | Lưu ý |
|---|---|---|
| `manager-gui` | Giao diện Manager qua browser | Không cần cho CI/CD text deployment |
| `manager-script` | Text interface phục vụ tự động hóa | Quyền rất nhạy cảm; không cấp đại trà |
| `manager-jmx` | JMX proxy của Manager | Có thể tiếp cận thao tác quản trị/runtime |
| `manager-status` | Chức năng xem trạng thái của Manager | Chỉ cấp cho người cần xem |
| `admin-gui` | Giao diện Host Manager | Chỉ dành cho quản trị Host đã được phê duyệt |
| `admin-script` | Text interface của Host Manager | Dành cho automation có kiểm soát |

Cấu hình user có thể đến từ `tomcat-users.xml` hoặc **Realm** khác, ví dụ database/LDAP tùy triển khai. Vì vậy, chỉ xem một file `tomcat-users.xml` chưa đủ để chứng minh không có tài khoản quản trị.

**Không nên trao đồng thời `manager-gui` và `manager-script` cho cùng một tài khoản.** Giao diện browser có cơ chế bảo vệ chống CSRF khác với text API; tách tài khoản và role giúp giảm rủi ro khi một tài khoản phiên trình duyệt bị lạm dụng.

Các quy tắc thực hành:

- Không dùng tài khoản chung kiểu `admin/admin` hoặc mật khẩu thử nghiệm.
- Không gán mọi role Manager/Host Manager cho mọi admin chỉ vì tiện.
- Tách tài khoản thao tác GUI, tài khoản pipeline và tài khoản chỉ xem trạng thái.
- Dùng bí mật mạnh, lưu trong secret manager và rotate theo chính sách.
- Khóa hoặc thu hồi tài khoản không còn cần thiết.
- Audit hoạt động quản trị, thay đổi role và các lần deploy.

## 9. Giới hạn mạng cho ứng dụng quản trị

Ngay cả khi cần giữ Manager/Host Manager, phương án an toàn hơn là **không cho phép truy cập trực tiếp từ Internet**. Kết hợp các lớp bảo vệ:

1. Chỉ mở thông qua VPN, bastion hoặc mạng vận hành chuyên dụng.
2. Reverse proxy/gateway quản trị có authentication và, nếu phù hợp, mTLS.
3. IP allowlist/denylist ở firewall hoặc proxy.
4. Role và credential tối thiểu bên trong Tomcat.
5. Giới hạn truy cập ở Context/Valve nếu phù hợp topology.
6. Access log, alert và quy trình xử lý khi bị truy cập trái phép.

Ví dụ một `RemoteAddrValve` minh họa cách chỉ cho phép loopback tại một Context:

~~~xml
<Context>
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

Đoạn ví dụ chỉ có ý nghĩa khi Tomcat **thực sự nhìn thấy IP client** là loopback. Nếu Tomcat đứng sau reverse proxy, địa chỉ remote mà Valve nhìn thấy có thể là IP của proxy. Không dùng một quy tắc loopback hoặc regex mẫu cho topology production mà không kiểm tra.

Nếu proxy cung cấp `X-Forwarded-For`, hãy cấu hình `RemoteIpValve` hoặc logic xử lý chỉ tin những proxy nội bộ được chỉ định. **Không cho client ngoài Internet tự quyết định IP nguồn bằng cách gửi header tùy ý.**

IP allowlist không thay thế credential; credential không thay thế firewall; TLS không thay thế quyền ứng dụng. Những lớp này phục vụ các mục tiêu khác nhau.

## 10. Vì sao 401, 403 và 404 cần được hiểu khác nhau?

Khi kiểm tra endpoint quản trị:

| HTTP status | Một cách diễn giải thường gặp | Điều chưa thể kết luận |
|---|---|---|
| 200 | Nội dung được trả về; cần kiểm tra đó có phải Manager thực sự không | Không chứng minh endpoint an toàn |
| 302/303 | Có thể redirect sang login hoặc trang khác | Không chứng minh ứng dụng quản trị không tồn tại |
| 401 | Đòi xác thực | Không chứng minh endpoint không thể bị khai thác qua credential |
| 403 | Bị cấm theo ACL/role/policy | Ứng dụng có thể vẫn được deploy và reachable từ nơi khác |
| 404 | Không tìm thấy route qua đường đang thử | Không chứng minh đã xóa ứng dụng trên mọi Host/Connector/backend |
| 502/503 | Proxy/backend không phục vụ request | Không chứng minh cấu hình đã được harden |

**Mục tiêu khi bỏ Manager là xác minh Context không được deploy ở đúng instance/Host**, không đơn thuần làm public proxy trả 404. Ngược lại, nếu giữ Manager có chủ đích, 403 với client không được phép là kết quả tốt nhưng vẫn cần xác thực, audit và kiểm thử từ mạng quản trị.

## 11. Connector HTTP/HTTPS: giảm cổng công khai

Tomcat có thể có nhiều Connector. Bản cài mẫu thường gợi ý cổng HTTP `8080`, HTTPS `8443` hoặc AJP `8009`, nhưng những giá trị này không phải cam kết của mọi bản cài.

Nguyên tắc:

- Chỉ mở các Connector thực sự được sử dụng.
- Nếu HTTPS kết thúc tại reverse proxy, Connector backend có thể chỉ bind loopback hoặc private IP.
- Không bind `0.0.0.0` một cách tùy tiện khi chỉ một proxy nội bộ cần truy cập.
- Dùng firewall hoặc security group để giới hạn nguồn kết nối.
- Nếu Tomcat trực tiếp phục vụ HTTPS, xác minh TLS policy, certificate và chain theo quy trình riêng.
- Tránh bật một HTTP Connector công khai "dự phòng" mà không có cơ chế redirect/bảo vệ rõ ràng.

Ví dụ Tomcat chỉ nhận HTTP từ reverse proxy trên cùng máy:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

Ví dụ không thích hợp khi reverse proxy chạy trên máy khác. Với topology đó, nên bind vào private IP cần thiết và dùng network ACL/firewall. Backend HTTP trong mạng nội bộ vẫn cần đánh giá nguy cơ nghe lén hoặc sửa request; nếu môi trường yêu cầu, triển khai TLS/mTLS cả đoạn proxy → Tomcat.

## 12. AJP: chỉ bật khi có lý do rõ ràng

AJP là giao thức dùng trong một số topology reverse proxy ↔ Tomcat. Nếu hệ thống đã dùng HTTP/HTTPS upstream và không có nhu cầu AJP, hãy **không cấu hình AJP Connector**.

Nếu phải dùng AJP:

- Bind tới interface private/loopback, không mở cho Internet.
- Chỉ cho proxy được ủy quyền truy cập tại firewall.
- Dùng secret được quản lý an toàn, áp dụng yêu cầu xác thực secret theo phiên bản.
- Kiểm tra các thuộc tính Request attributes được phép và chính sách protocol tương ứng.
- Cập nhật Tomcat và thực hiện kiểm thử cấu hình; không sao chép các ví dụ AJP cũ không có kiểm soát mạng.

Ví dụ AJP giới hạn cho proxy cùng máy, cần đối chiếu thuộc tính với phiên bản đang chạy:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_STRONG_SHARED_SECRET" />
~~~

Ví dụ chỉ minh họa. `REPLACE_WITH_STRONG_SHARED_SECRET` **không phải mật khẩu sử dụng thực tế**; proxy và Tomcat phải dùng cùng secret được cấp từ nguồn an toàn.

Hệ thống không dùng AJP sẽ an toàn hơn khi **Connector không tồn tại** thay vì chỉ mở cổng và trông chờ vào một ACL chưa được kiểm thử.

## 13. Shutdown listener và cổng điều khiển nội bộ

Một số cấu hình Tomcat có `Server` shutdown listener, từng thường sử dụng một cổng local như 8005. Đây **không phải HTTP endpoint** và không thể được bảo vệ chỉ bằng Filter/Realm của web application.

Ví dụ vô hiệu hóa shutdown listener khi mô hình quản lý tiến trình cho phép:

~~~xml
<Server port="-1">
    <!-- Service và các thành phần khác -->
</Server>
~~~

Đặt `port="-1"` vô hiệu hóa shutdown port của Tomcat theo cơ chế được hỗ trợ. Tuy nhiên, một số cách vận hành bằng script `catalina.sh stop` có thể phụ thuộc shutdown listener. Trước khi thay đổi:

1. Xác nhận hệ thống dùng systemd, Windows Service hoặc orchestration để điều khiển tiến trình.
2. Kiểm tra quy trình stop/graceful shutdown vẫn hoạt động theo cách mới.
3. Nếu giữ shutdown listener, đảm bảo cổng chỉ bind local và chỉ người/tiến trình được ủy quyền dùng.
4. Kiểm thử khởi động và dừng bình thường trên staging.

Không cho phép shutdown listener nhận kết nối qua mạng ngoài để tiện quản trị. **Tắt cổng nhưng làm hỏng khả năng dừng sạch service** cũng không phải hardening thành công.

## 14. JMX remote và các API giám sát có quyền cao

JMX có thể giúp quan sát JVM, ThreadPool, Session Manager và tài nguyên Tomcat. Nhưng JMX remote cũng có thể mở quyền điều khiển runtime lớn hơn nhiều so với việc chỉ đọc metrics.

Lưu ý:

- Một Tomcat không mặc định cần mở JMX/RMI ra mạng ngoài.
- JMX remote dùng RMI có thể liên quan nhiều hơn một port và thông tin hostname được quảng bá; không chỉ kiểm tra một cổng.
- Không tắt authentication/TLS chỉ để một exporter kết nối thuận tiện.
- Giới hạn JMX vào kênh quản trị riêng hoặc dùng mô hình exporter/agent bảo vệ phù hợp.
- Nếu dùng JMX proxy của Manager, đó vẫn là bề mặt nhạy cảm và phụ thuộc ứng dụng Manager được deploy.
- Bảo vệ quyền truy cập các MBean có operation thay đổi cấu hình hoặc trạng thái runtime.

Nếu chỉ cần telemetry, ưu tiên cơ chế xuất metrics có giới hạn quyền và truy cập mạng thay vì đưa toàn bộ JMX management interface ra Internet.

## 15. Giảm rò rỉ thông tin từ lỗi và banner

Trang lỗi mặc định có thể làm lộ version, stack trace hoặc chi tiết triển khai nếu cấu hình không phù hợp. Cần phân biệt **giảm thông tin hiển thị** với **vá nguyên nhân lỗ hổng**: ẩn banner không làm phiên bản Tomcat cũ an toàn hơn.

Ví dụ `ErrorReportValve` ở phạm vi Host:

~~~xml
<Host name="shop.example.com" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false" />
</Host>
~~~

Các thuộc tính giúp hạn chế nội dung báo lỗi mặc định trong những tình huống Valve này xử lý. Ứng dụng vẫn phải có error handling an toàn riêng; Tomcat không thể thay một controller đang tự trả về stack trace trong HTML/API.

Cũng nên kiểm tra:

- HTTP `Server` header và cơ chế ghi đè/ẩn của proxy.
- Các header `X-Powered-By` nếu được bật.
- Trang lỗi 400/404/500 không chứa đường dẫn filesystem, cấu hình, token hoặc SQL.
- Debug endpoint và exception log chỉ xuất hiện trên kênh nội bộ.
- Không ghi request header/cookie nhạy cảm vào access log.

Cấu hình giảm banner thường là kiểm soát bổ trợ, **không phải biện pháp bảo mật cốt lõi** thay thế cập nhật phiên bản, ACL và quản lý quyền.

## 16. Các tùy chọn DefaultServlet cần được giữ an toàn

Tomcat có `DefaultServlet` phục vụ tài nguyên tĩnh. Trong phần lớn ứng dụng, một số hành vi cần chú ý:

- **Directory listing:** không bật liệt kê thư mục nếu ứng dụng không yêu cầu.
- **Read-only:** DefaultServlet không nên nhận thao tác ghi/tạo/xóa tài nguyên từ HTTP client.
- **Static assets:** vẫn cần phục vụ CSS/JS/ảnh hợp lệ của ứng dụng.
- **WEB-INF và META-INF:** các đường dẫn được container bảo vệ không được công khai trực tiếp.

Ví dụ các init-param có thể nằm trong khai báo DefaultServlet tương ứng:

~~~xml
<init-param>
    <param-name>listings</param-name>
    <param-value>false</param-value>
</init-param>
<init-param>
    <param-name>readonly</param-name>
    <param-value>true</param-value>
</init-param>
~~~

Đây là **đoạn cấu hình bên trong khai báo Servlet có sẵn**, không phải XML để dán ở cấp gốc. Mặc định cụ thể cần kiểm tra trên phiên bản Tomcat đang chạy, và không được chỉnh sửa servlet mapping làm hỏng static resources hoặc JSP của ứng dụng.

Nếu một API nghiệp vụ dùng HTTP PUT/DELETE, điều đó **không đồng nghĩa** DefaultServlet cần mở quyền ghi. Hãy triển khai phương thức đó trong Servlet/controller nghiệp vụ có xác thực, phân quyền và validation riêng.

## 17. ROOT Context và virtual host mặc định

`ROOT` có context path rỗng, thường phục vụ URL `/`. Có ba tình huống:

1. ROOT chỉ là trang chào mừng của Tomcat: thường không cần trên domain production.
2. ROOT là ứng dụng nghiệp vụ hợp lệ: phải giữ và bảo vệ như các Context khác.
3. Không có ROOT Context: request tới `/` có thể trả 404 tùy mapping và cấu hình.

Ngoài ra, Engine có `defaultHost`. Nếu hostname HTTP không khớp một Catalina Host/Alias, Tomcat có thể chọn default Host. Hãy cấu hình fallback có chủ đích và tránh để một ứng dụng quản trị hoặc tenant nhạy cảm xuất hiện khi truy cập bằng hostname bất kỳ.

Cần kiểm tra cả:

- SNI chọn certificate trong TLS handshake.
- HTTP Host hoặc `:authority` chọn Catalina Host.
- Alias/defaultHost của Engine.
- Context path và mapping của ROOT.
- Hành vi reverse proxy khi client gửi Host lạ.

HSTS, SNI và certificate hợp lệ không tự giới hạn Host header tùy ý. Đây là những lớp xử lý khác nhau.

## 18. Quyền hệ điều hành và bất biến của artifact

Một ứng dụng quản trị bị lộ đặc biệt nguy hiểm khi tiến trình Tomcat có quyền ghi quá rộng lên cấu hình, WAR và thư mục hệ thống.

Nguyên tắc:

- Tomcat chạy bằng tài khoản service chuyên dụng, không dùng root/Administrator nếu không có lý do bắt buộc.
- Tài khoản Tomcat chỉ có quyền đọc đối với artifact và cấu hình không cần sửa lúc runtime.
- Chỉ cấp quyền ghi vào `logs`, `temp`, `work` và vị trí ứng dụng thật sự cần.
- Quy trình deploy có tài khoản và audit riêng; không dùng cùng credential với tài khoản duyệt giao diện quản trị.
- Không lưu private key và database password trong WAR hoặc chỗ đọc được bởi mọi local user.
- Cập nhật file qua image/config management/CI-CD được kiểm soát, tránh sửa nóng.
- Phân biệt `CATALINA_HOME` (bản cài) và `CATALINA_BASE` (cấu hình/runtime của instance).

Ví dụ quyền theo mô hình:

~~~text
/srv/tomcat/
├── installation/       (CATALINA_HOME, read-only với user tomcat)
└── instance1/
    ├── conf/           (chỉ đọc với tomcat nếu không cần ghi)
    ├── webapps/        (artifact từ pipeline đã phê duyệt)
    ├── logs/           (tomcat được ghi)
    ├── temp/           (tomcat được ghi)
    └── work/           (tomcat được ghi)
~~~

Không áp dụng `chmod -R 777` để chữa lỗi deploy. Tài khoản Tomcat thường vẫn cần ghi `work`/`temp` cho JSP và các hoạt động runtime; không thể làm toàn bộ `CATALINA_BASE` read-only mà không đánh giá tác động.

## 19. Cập nhật Tomcat và kiểm soát dependency

Giảm bề mặt quản trị không thay thế cập nhật bản vá. Một hệ thống đã xóa `examples` nhưng vẫn chạy Tomcat/JDK có lỗi đã được công bố vẫn có rủi ro.

Nên có quy trình:

1. Theo dõi security advisory và vòng đời hỗ trợ của nhánh Tomcat/JDK đang dùng.
2. Kiểm tra phiên bản triển khai thực tế ở mỗi instance, không chỉ version trong image tag.
3. Chuẩn bị artifact/image vá lỗi và thử trên staging.
4. Kiểm tra tương thích Servlet namespace, WAR, Connector, TLS và các thư viện.
5. Rollout với monitoring và khả năng rollback.
6. Xác minh sau rollout không có ứng dụng mặc định hoặc role quản trị bị cài lại.

Khi cập nhật bản phân phối, nếu file stock được copy trở lại `appBase`, baseline hardening phải **tái áp dụng tự động**. Dùng kiểm tra trong pipeline/image để ngăn việc tái xuất hiện của `manager`, `host-manager`, `docs` hoặc `examples` ngoài ý muốn.

## 20. Kiểm thử endpoint từ ngoài và từ trong

Không chỉ kiểm tra file trên đĩa. Hãy kiểm thử route theo đúng hostname, port và nguồn mạng.

Ví dụ request từ máy kiểm thử được phép:

~~~bash
# Thay hostname bằng domain staging thực tế.
curl -sS -o /dev/null -w 'root=%{http_code}\n' \
  https://shop.example.com/

curl -sS -o /dev/null -w 'examples=%{http_code}\n' \
  https://shop.example.com/examples/

curl -sS -o /dev/null -w 'docs=%{http_code}\n' \
  https://shop.example.com/docs/

curl -sS -o /dev/null -w 'manager=%{http_code}\n' \
  https://shop.example.com/manager/html

curl -sS -o /dev/null -w 'host-manager=%{http_code}\n' \
  https://shop.example.com/host-manager/html
~~~

Không dùng `--insecure` để che lỗi chứng thư TLS trong bài kiểm tra production. Nếu dùng CA nội bộ, cung cấp `--cacert` tương ứng.

Sau đó kiểm tra **backend trực tiếp** theo quy trình được phép. Nếu proxy trả 404 nhưng backend vẫn cho truy cập `/manager` qua HTTP 8080 từ một mạng khác, vẫn còn rủi ro.

Có thể dùng `curl --resolve` để hướng request HTTPS đến một node nhất định mà vẫn giữ hostname/SNI hợp lệ:

~~~bash
# 192.0.2.10 là IP tài liệu mẫu, thay bằng IP staging.
curl --resolve shop.example.com:443:192.0.2.10 \
  -sS -o /dev/null -w '%{http_code}\n' \
  https://shop.example.com/manager/html
~~~

Với multi-instance, kiểm tra tất cả node và mọi Catalina Host liên quan. HTTP 404 chỉ là một tín hiệu; để kết luận app đã bị loại bỏ, đối chiếu danh sách Context deploy của runtime và cấu hình artifact.

## 21. Kiểm tra các cổng đang mở

Trên Linux, có thể kiểm tra socket lắng nghe:

~~~bash
ss -ltnp
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Không chỉ nhìn con số port: cần đối chiếu PID, interface bind, firewall/security group và chức năng thực tế.

| Cổng ví dụ | Có thể liên quan | Điều cần quyết định |
|---|---|---|
| 8080 | HTTP Connector | Chỉ public nếu có chủ đích; thường chỉ cần private/backend |
| 8443 | HTTPS Connector | Kiểm tra TLS và nguồn truy cập |
| 8009 | AJP | Nếu không dùng, không bật |
| 8005 | Shutdown listener | Cân nhắc `port=-1` hoặc bind local theo nhu cầu |
| Cổng JMX/RMI | Quản trị JVM từ xa | Chỉ cho mạng quản trị và xác thực bảo mật |
| Cổng khác | Monitoring agent, debug, application-specific | Kiểm kê và giới hạn từng endpoint |

Các cổng trên chỉ mang tính minh họa. Port thật có thể khác hoặc không tồn tại. Một số cổng còn có thể do process khác chiếm; không quy mọi socket trên máy cho Tomcat.

## 22. Logging và phát hiện truy cập vào bề mặt quản trị

Sau hardening vẫn cần khả năng phát hiện một endpoint bị truy cập bất thường. Các nguồn dữ liệu:

- Access log của reverse proxy/load balancer.
- Access log Tomcat và application log.
- Log deploy, reload, undeploy Context.
- Audit thao tác của pipeline, secret manager và tài khoản quản trị.
- Firewall/IDS event khi có kết nối đến AJP, JMX hoặc cổng không mong muốn.
- Kiểm kê artifact và configuration drift theo chu kỳ.

Một số tín hiệu đáng cảnh báo:

- Nhiều lần gọi tới `/manager/html`, `/manager/text` hoặc `/host-manager` từ mạng không được phép.
- Request tới `/examples` hoặc `/docs` trên instance production sau baseline.
- Tạo user/role quản trị mới ngoài quy trình change approval.
- Xuất hiện một Context mới không có trong deployment manifest.
- Connector/JMX port bắt đầu lắng nghe trên public interface.
- Host Manager hoặc Manager được bật lại sau nâng cấp.

Đừng log Authorization header, password, session cookie hoặc nguyên token. Nếu cần correlation, dùng request ID hoặc audit event ID độc lập. Các cảnh báo có thể nhiều false positive do bot dò quét; mục tiêu là phân biệt probing bên ngoài với thay đổi trạng thái quản trị thật.

## 23. Quy trình rollback khi loại bỏ ứng dụng mặc định

Một thay đổi hardening cần có rollback rõ ràng nếu ảnh hưởng vận hành:

1. Đóng băng manifest phiên bản và cấu hình Tomcat hiện tại.
2. Kiểm tra ai đang dùng Manager/Host Manager cho deploy, stop/reload, log access hoặc kiểm tra trạng thái.
3. Chuẩn bị pipeline triển khai thay thế trước khi loại bỏ.
4. Tạo artifact/image tối giản và thử ở staging.
5. Kiểm tra toàn bộ route và chức năng nghiệp vụ, đặc biệt health check và ROOT path.
6. Thực hiện rolling deployment theo từng instance, có đủ node phục vụ.
7. Quan sát 4xx/5xx, login/session, deployment log và các công cụ vận hành.
8. Nếu phải rollback, đưa trở lại **bản cấu hình đã được phê duyệt**, không mở lại mọi ứng dụng quản trị ngoài chính sách.
9. Ghi nhận nguyên nhân và cập nhật baseline/pipeline.

**Không phục hồi ứng dụng quản trị chỉ vì đội ngũ không còn khả năng thao tác bằng tay** mà chưa kiểm tra role, network isolation và audit. Nếu quy trình deploy hợp lệ còn phụ thuộc Manager, phải có phương án thay thế hoặc giữ Manager trong mạng quản trị được bảo vệ đúng cách.

## 24. Những ngộ nhận phổ biến

| Ngộ nhận | Thực tế |
|---|---|
| "Trả 404 là đã xóa Manager" | Proxy có thể chặn; backend hoặc Host khác vẫn còn deploy |
| "Chỉ cần xóa `manager.war`" | Manager thường có thư mục exploded/Context descriptor; bản packaging cũng khác nhau |
| "Tomcat mặc định luôn có admin/admin" | Không có một tài khoản mặc định chung đáng tin; phải kiểm kê Realm thực tế |
| "Role chỉ xem trạng thái không có rủi ro" | Status có thể lộ metadata; vẫn cần hạn chế và audit |
| "VPN đủ bảo vệ mọi quyền Manager" | Còn credential, role, endpoint và hoạt động nội bộ cần kiểm soát |
| "AJP là HTTP nên Filter bảo vệ được" | AJP có giao thức và bề mặt riêng; cần hạn chế Connector/network |
| "Tắt shutdown port thì không dừng được Tomcat" | Có nhiều cơ chế dừng theo service manager; phải chọn và kiểm thử tương thích |
| "Ẩn version là đã vá lỗi bảo mật" | Phải cập nhật bản vá và giảm quyền/bề mặt thật |
| "Xóa examples sau deploy là đủ" | AutoDeploy, upgrade hoặc image mới có thể tạo lại |
| "Chỉ cần scan từ Internet" | Backend, host nội bộ và management network vẫn phải được xác minh |

## 25. Bài thực hành hardening trên staging

Giả sử một Tomcat 10.1 chạy hai ứng dụng `/shop` và `/api` phía sau reverse proxy. Bản cài ban đầu còn `docs`, `examples`, `manager` và trang ROOT chào mừng.

**Mục tiêu:** ngoài `/shop` và `/api`, không có ứng dụng stock ngoài nhu cầu; HTTP backend chỉ truy cập từ proxy; không bật AJP/JMX remote; vẫn deploy và rollback được qua CI/CD.

Thực hành theo bước:

1. Xác định `CATALINA_HOME`, `CATALINA_BASE` và user của Tomcat service.
2. Kiểm kê Host/Context/Connector đang chạy và source artifact.
3. Xác nhận pipeline triển khai WAR không cần Manager; chuẩn bị alternative rollback.
4. Tạo bản image/bản cài thử chỉ chứa ứng dụng `shop` và `api` ở appBase; không đưa docs/examples/Manager/Host Manager/stock ROOT vào nếu không cần.
5. Giữ Connector backend bind đúng interface và firewall chỉ cho proxy truy cập.
6. Nếu không dùng AJP và JMX remote, xác nhận không có listener tương ứng.
7. Đặt chính sách ErrorReportValve và kiểm tra trang lỗi không lộ stack trace.
8. Khởi động staging, xem deployment logs và danh sách Context.
9. Từ mạng không tin cậy, thử các endpoint `/manager`, `/host-manager`, `/docs`, `/examples` và kiểm tra đường truy cập bị chặn/không tồn tại theo thiết kế.
10. Từ mạng vận hành, kiểm tra các thành phần còn được phê duyệt và khả năng deploy/rollback.
11. Thử GET/POST hợp lệ trên `/shop` và `/api`, static assets, login, session và readiness.
12. Lưu bằng chứng: manifest Context, open ports, kết quả HTTP, commit image/config, ngày kiểm tra.

Nếu ứng dụng Manager được giữ cho thao tác vận hành, thay mục tiêu "loại bỏ hoàn toàn" bằng "chỉ truy cập qua kênh quản trị riêng, role tối thiểu và audit". Kết quả bài lab phải phù hợp với kiến trúc đã được duyệt.

## 26. Checklist production giảm bề mặt quản trị

- [ ] Đã kiểm kê đúng `CATALINA_BASE`, Engine, Host, `appBase`, `docBase` và các Context đang deploy.
- [ ] Không có `examples` và `docs` trên node production nếu không có nhu cầu đã phê duyệt.
- [ ] Đã xác định rõ ROOT là ứng dụng nghiệp vụ hay stock welcome page; không xóa nhầm ROOT nghiệp vụ.
- [ ] Manager và Host Manager bị gỡ khỏi môi trường production không cần chức năng này.
- [ ] Nếu giữ Manager/Host Manager, đã giới hạn mạng, auth, role và audit cho từng chức năng.
- [ ] Không có tài khoản test, mật khẩu yếu hoặc credential quản trị dùng chung.
- [ ] Tài khoản GUI và automation text API được tách quyền phù hợp.
- [ ] Connector chỉ bind những IP/port cần thiết; backend không mở public ngoài chủ đích.
- [ ] AJP không được bật nếu không dùng; nếu dùng có secret và ACL phù hợp.
- [ ] JMX remote không public; authentication/TLS và firewall được kiểm thử nếu có.
- [ ] Shutdown listener được xử lý phù hợp cách quản lý service và đã thử stop/start.
- [ ] ErrorReportValve/error handling không lộ stack trace, version, đường dẫn, token.
- [ ] DefaultServlet không bật directory listing hoặc writable mode ngoài yêu cầu.
- [ ] Service account Tomcat không chạy root và quyền ghi được giới hạn.
- [ ] Baseline hardening được tự động áp dụng lại khi nâng cấp/image rebuild.
- [ ] Đã kiểm thử public proxy và backend, trên mọi Host/instance, không chỉ một URL.
- [ ] Có giám sát sự xuất hiện lại của Context quản trị, cổng mới và thay đổi role.
- [ ] CI/CD, health check, deploy/rollback vẫn hoạt động sau hardening.
- [ ] Có bằng chứng staging và phương án khôi phục bản cấu hình đã được duyệt.

**Kết luận:** Giảm bề mặt tấn công của Apache Tomcat là kết hợp **loại bỏ ứng dụng không cần thiết**, **cô lập chức năng quản trị cần giữ**, **giới hạn giao thức/cổng và quyền hệ điều hành**, rồi **kiểm chứng trạng thái thực ở từng instance**. `/manager` bị chặn tại proxy không đồng nghĩa đã được undeploy, còn xóa `examples` không thay thế vá lỗi Tomcat/JDK. Một baseline tốt có thể triển khai lại bằng automation, có audit, có rollback và không làm mất những chức năng nghiệp vụ hợp lệ.

