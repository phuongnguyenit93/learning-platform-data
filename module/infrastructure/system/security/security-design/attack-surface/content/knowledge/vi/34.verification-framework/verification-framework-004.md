# Virtual host review: rà soát cấu hình máy chủ ảo

## Mục tiêu bài học

Sau bài học này, người học có thể:

- Giải thích cách virtual host ánh xạ tên miền và cổng mạng tới website hoặc dịch vụ phía sau.
- Lập inventory virtual host từ DNS, chứng thư TLS, reverse proxy, web server, load balancer và nền tảng container.
- Kiểm tra cách hệ thống xử lý `Host`, SNI, tên miền mặc định, alias, wildcard và yêu cầu không khớp.
- Phát hiện cấu hình cũ, host không có chủ sở hữu, backend lộ ngoài dự kiến và lỗi phân tách tenant.
- Ghi nhận bằng chứng, ưu tiên rủi ro, khắc phục và xác minh lại trong phạm vi được ủy quyền.

## 1. Virtual host và vai trò trong bề mặt tấn công

Virtual host (máy chủ ảo) là cấu hình cho phép một máy chủ hoặc một địa chỉ IP phục vụ nhiều website hay dịch vụ dựa trên tên host, cổng hoặc thông tin TLS. Ví dụ, `portal.example.test` và `api.example.test` có thể cùng trỏ tới một địa chỉ IP nhưng được định tuyến tới hai backend khác nhau.

Virtual host thường được cấu hình tại:

- Web server như Nginx hoặc Apache HTTP Server.
- Reverse proxy, API gateway, ingress controller hoặc service mesh gateway.
- Load balancer của cloud hoặc thiết bị mạng.
- Nền tảng hosting, container platform hoặc dịch vụ web được quản lý.

Virtual host là một phần của bề mặt tấn công vì cấu hình sai có thể làm lộ website thử nghiệm, trang quản trị, nội dung mặc định, backend nội bộ hoặc ứng dụng thuộc tenant khác. Một tên miền cũ vẫn còn bản ghi DNS có thể dẫn tới dịch vụ đã ngừng quản lý; một wildcard có thể đưa hostname ngoài dự kiến vào cùng một ứng dụng; một default virtual host quá rộng có thể phục vụ nội dung cho mọi Host không được nhận diện.

Rà soát virtual host nhằm trả lời bốn câu hỏi: hệ thống đang phục vụ những hostname nào; mỗi hostname được định tuyến đến đâu; mỗi host được bảo vệ bằng xác thực và TLS ra sao; và hệ thống phản hồi thế nào với hostname không hợp lệ hoặc không còn được quản lý.

## 2. Phân biệt DNS, Host header và SNI

Ba khái niệm này liên quan nhưng đảm nhiệm các bước khác nhau:

| Thành phần | Vai trò | Câu hỏi khi rà soát |
|---|---|---|
| DNS | Phân giải hostname thành địa chỉ IP hoặc alias | Hostname trỏ tới địa chỉ nào? Bản ghi còn cần thiết và có chủ sở hữu không? |
| HTTP `Host` | Cho máy chủ HTTP biết hostname mà client yêu cầu | Hostname nào được chọn để định tuyến request? Host không hợp lệ có bị từ chối không? |
| TLS SNI | Cho máy chủ TLS biết tên máy chủ client muốn kết nối trong quá trình bắt tay TLS | Chứng thư nào được trình bày? SNI không khớp có bị xử lý an toàn không? |

Với HTTPS, client thường gửi SNI trong TLS handshake trước khi gửi HTTP request có `Host`. Reverse proxy có thể dùng cả hai thông tin để chọn chứng thư và backend. Nếu hai giá trị không nhất quán, kết quả phụ thuộc vào cấu hình từng lớp. Đây là điểm cần kiểm tra vì kiểm tra riêng DNS hoặc chỉ mở trang bằng trình duyệt không thể hiện đầy đủ hành vi định tuyến.

Ví dụ, DNS của `portal.example.test` trỏ tới load balancer. Load balancer chọn chứng thư dựa trên SNI, sau đó chuyển request đến reverse proxy. Reverse proxy đọc HTTP `Host` để chọn virtual host và backend. Ứng dụng lại có thể dùng hostname để tạo liên kết tuyệt đối trong email hoặc redirect. Một lỗi ở bất kỳ lớp nào cũng có thể tạo đường truy cập ngoài dự kiến.

## 3. Rủi ro thường gặp

| Rủi ro | Tình huống | Tác động có thể xảy ra |
|---|---|---|
| Default vhost để lộ nội dung | Host lạ nhận được trang mặc định, thư mục tệp hoặc ứng dụng nội bộ | Tiết lộ thông tin, lộ giao diện quản trị hoặc làm lộ dịch vụ không được công bố |
| Virtual host cũ | Hostname vẫn hoạt động sau khi ứng dụng hoặc dự án đã ngừng | Truy cập tài nguyên lỗi thời, cấu hình yếu hoặc backend không còn chủ sở hữu |
| Dangling DNS/CNAME | DNS trỏ tới dịch vụ bên ngoài đã bị gỡ hoặc tài nguyên cloud không còn được cấp | Có nguy cơ bị chiếm quyền hostname nếu nhà cung cấp cho phép đăng ký lại tài nguyên đó |
| Wildcard quá rộng | Nhiều hostname tùy ý cùng được đưa tới một ứng dụng | Vượt ranh giới tenant, nhận diện sai host hoặc tạo đường truy cập không được dự kiến |
| Alias không được kiểm soát | `ServerAlias`, hostname phụ hoặc route bổ sung không có inventory | Bỏ sót host thử nghiệm, host cũ hoặc host dùng cho quản trị |
| Sai lệch Host và SNI | Chứng thư được chọn theo một tên nhưng ứng dụng định tuyến theo tên khác | Định tuyến nhầm, lỗi phân tách tenant hoặc hành vi xác thực không nhất quán |
| Tin cậy Host header | Ứng dụng dùng Host do client gửi để tạo URL, redirect hoặc liên kết reset mật khẩu | Host header injection, liên kết độc hại hoặc cache poisoning trong cấu hình phù hợp |
| Backend bị truy cập trực tiếp | Backend có IP/cổng riêng vẫn mở công khai, bỏ qua reverse proxy | Bỏ qua TLS, WAF, xác thực hoặc chính sách giới hạn truy cập tại proxy |
| Cấu hình TLS không nhất quán | Host thiếu chứng thư phù hợp, dùng chứng thư mặc định hoặc giao thức yếu | Cảnh báo chứng thư, giảm bảo vệ kết nối hoặc lộ hostname qua metadata chứng thư |
| Tài nguyên thử nghiệm bị công khai | Dev, staging, preview hoặc trang debug được ánh xạ vào host có thể truy cập | Lộ dữ liệu thử nghiệm, cấu hình, endpoint nội bộ hoặc chức năng chưa hoàn thiện |

Không phải mọi hostname phụ đều là lỗi. Rủi ro phụ thuộc vào chủ sở hữu, mục đích, dữ liệu, quyền truy cập, backend và thời hạn tồn tại. Kết quả rà soát cần phân biệt host được phê duyệt với host chưa xác định hoặc đã hết nhu cầu.

## 4. Phạm vi và nguồn dữ liệu cần đối chiếu

Trước khi kiểm tra, xác nhận phạm vi domain, IP, môi trường, tài khoản cloud và hệ thống được phép rà soát. Xác định rõ có bao gồm hostname nội bộ, staging, preview, wildcard, IPv6 và các cổng khác 80/443 hay không. Chỉ thực hiện truy vấn hoặc kiểm thử chủ động trên tài sản thuộc phạm vi được ủy quyền.

Không có một nguồn inventory duy nhất luôn đầy đủ. Hãy đối chiếu nhiều nguồn:

1. **DNS:** zone file, bản ghi A/AAAA/CNAME/ALIAS, wildcard, TTL và lịch sử thay đổi.
2. **Chứng thư TLS:** danh sách chứng thư được cấp, SAN, hostname, ngày hết hạn, issuer và nơi triển khai.
3. **Web server và reverse proxy:** `server_name`, `ServerName`, `ServerAlias`, listener, default server, route và upstream.
4. **Load balancer/API gateway:** listener, rule theo host/path, certificate mapping, backend pool và health check.
5. **Container/Kubernetes:** Ingress, Gateway API, service, ingress class, annotation và namespace sở hữu.
6. **Cloud và hosting:** tài nguyên public, custom domain, endpoint được quản lý, CDN, object storage website và trạng thái tài nguyên.
7. **CMDB và nhóm vận hành:** chủ sở hữu, mục đích nghiệp vụ, phân loại dữ liệu, môi trường và ngày dự kiến ngừng hoạt động.
8. **Log truy cập:** hostname thực tế nhận request, mã trạng thái, nguồn truy cập và backend đã xử lý.

Một chứng thư có hostname trong SAN không chứng minh hostname đang hoạt động; một bản ghi DNS cũng không chứng minh backend còn được quản lý. Inventory cần ghi nguồn, thời điểm thu thập và mức độ tin cậy của từng phát hiện.

## 5. Quy trình rà soát virtual host

### Bước 1 — Xác định phạm vi và chủ sở hữu

Ghi rõ domain gốc, hostname, dải IP, môi trường, cổng, nền tảng và người phê duyệt. Xác nhận giới hạn kiểm thử, thời gian thực hiện, nguồn truy cập được phép và quy trình báo cáo sự cố nếu phát hiện dữ liệu nhạy cảm. Không tự mở rộng sang domain của bên thứ ba chỉ vì nó xuất hiện trong chứng thư hoặc bản ghi tham chiếu.

### Bước 2 — Lập inventory hostname

Thu thập hostname từ DNS, chứng thư, cấu hình server/proxy, load balancer, Ingress và CMDB. Chuẩn hóa tên miền (chữ thường, dấu chấm cuối nếu có, wildcard và alias), loại bỏ bản ghi trùng nhưng vẫn giữ nguồn gốc. Với mỗi hostname, ghi nhận tối thiểu:

- Hostname đầy đủ và các alias/wildcard liên quan.
- Bản ghi DNS, địa chỉ IPv4/IPv6, CNAME đích và TTL.
- Cổng, giao thức, chứng thư TLS và thời hạn chứng thư.
- Virtual host hoặc rule định tuyến, backend/upstream và môi trường.
- Chủ sở hữu kỹ thuật, chủ sở hữu nghiệp vụ, mục đích và phân loại dữ liệu.
- Trạng thái: đang dùng, thử nghiệm, chuẩn bị ngừng, đã ngừng hoặc chưa xác định.

So sánh các nguồn để tìm hostname chỉ xuất hiện trong một nguồn, chẳng hạn có DNS nhưng không có chủ sở hữu, có chứng thư nhưng không thấy cấu hình hiện hành, hoặc có vhost nhưng không có bản ghi DNS được công bố. Những khác biệt này là đầu mối điều tra, chưa phải kết luận lỗi.

### Bước 3 — Kiểm tra phân giải DNS và đích đến

Xác minh hostname trỏ tới địa chỉ dự kiến và kiểm tra cả A, AAAA, CNAME khi thuộc phạm vi. Với CNAME tới nhà cung cấp bên ngoài, xác nhận tài nguyên đích còn tồn tại và thuộc tài khoản được quản lý. Kiểm tra wildcard có cần thiết không và có bao phủ tên ngoài dự kiến không.

Ví dụ truy vấn DNS cho một hostname được phê duyệt:

```bash
dig +short portal.example.test A
dig +short portal.example.test AAAA
dig +short portal.example.test CNAME
```

Nếu phát hiện CNAME trỏ tới tài nguyên đã bị xóa, không tự đăng ký hoặc chiếm lại tài nguyên đó để thử. Ghi lại bản ghi, nhà cung cấp, trạng thái tài nguyên và chuyển cho chủ sở hữu DNS/cloud xử lý theo quy trình. Xóa hoặc cập nhật bản ghi sau khi xác nhận phụ thuộc và tác động nghiệp vụ.

### Bước 4 — Kiểm tra phản hồi theo Host và SNI

Thực hiện kiểm tra ở mức độ phù hợp với phạm vi. Với mỗi hostname, xác nhận chứng thư, mã trạng thái, redirect, tiêu đề phản hồi, nội dung trang và backend dự kiến. Kiểm tra hostname không tồn tại có bị từ chối hoặc trả về trang an toàn hay bị đưa vào website khác.

Ví dụ kết nối tới một IP đã được phê duyệt trong khi vẫn dùng hostname hợp lệ:

```bash
curl --resolve portal.example.test:443:192.0.2.10 -i https://portal.example.test/
```

Ví dụ giữ SNI là `portal.example.test` nhưng gửi HTTP Host khác để quan sát quy tắc định tuyến:

```bash
curl --resolve portal.example.test:443:192.0.2.10 -H "Host: unknown.example.test" -i https://portal.example.test/
```

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu; thay bằng IP thử nghiệm đã được phê duyệt. Lệnh thứ hai chỉ dùng trong kiểm thử có kiểm soát. Kết quả cần được diễn giải cùng log proxy và cấu hình, vì CDN hoặc gateway có thể thay đổi Host trước khi chuyển tiếp.

Có thể kiểm tra chứng thư được trình bày cho SNI cụ thể bằng:

```bash
openssl s_client -connect 192.0.2.10:443 -servername portal.example.test -brief
```

Không tắt xác minh chứng thư để biến một kết nối lỗi thành kết quả đạt. Nếu cần kiểm tra trường hợp SNI/Host không khớp, ghi rõ giá trị từng trường và xác nhận bằng log ở lớp TLS, proxy và ứng dụng.

### Bước 5 — Rà soát cấu hình server và proxy

Kiểm tra các điểm sau:

- Mỗi hostname có `server_name`, `ServerName` hoặc host rule rõ ràng; alias chỉ gồm tên đã phê duyệt.
- Default virtual host có hành vi từ chối an toàn, không để lộ trang mặc định, thư mục hoặc ứng dụng nội bộ.
- Wildcard được giới hạn theo nhu cầu; không đưa mọi hostname tùy ý vào một tenant hoặc backend nhạy cảm.
- HTTP được chuyển hướng tới HTTPS theo chính sách; chứng thư và cấu hình TLS phù hợp cho từng hostname.
- Backend chỉ nhận lưu lượng từ proxy/gateway được tin cậy nếu thiết kế yêu cầu; cổng quản trị và cổng nội bộ không bị mở công khai.
- Header chuyển tiếp như `X-Forwarded-Host`, `X-Forwarded-Proto` và `Forwarded` chỉ được tin cậy khi đến từ proxy đã xác thực.
- Ứng dụng kiểm tra Host theo allowlist và dùng public origin đã cấu hình để tạo URL nhạy cảm.
- Route tới admin, debug, health, metrics và endpoint nội bộ có xác thực hoặc giới hạn mạng phù hợp.
- Không bật directory listing, trang lỗi chi tiết, server status hoặc banner tiết lộ thông tin không cần thiết.
- Cấu hình không còn tham chiếu hostname, upstream, chứng thư hoặc secret đã hết hạn.

Với Nginx, có thể xem danh sách server block và listener bằng cấu hình hiệu lực. Lệnh `nginx -T` xuất toàn bộ cấu hình, vì vậy chỉ chạy với quyền phù hợp và lưu/hiển thị kết quả ở nơi được kiểm soát; cần che secret trước khi chia sẻ.

```bash
nginx -T
```

Với Apache HTTP Server, `apachectl -S` hiển thị cách ánh xạ virtual host theo địa chỉ và cổng:

```bash
apachectl -S
```

Ví dụ cấu hình Nginx minh họa một default vhost từ chối hostname không được nhận diện:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/default.crt;
    ssl_certificate_key /etc/nginx/tls/default.key;
    return 444;
}

server {
    listen 443 ssl;
    server_name portal.example.test;
    # Cấu hình TLS và proxy tới backend đã được phê duyệt
}
```

`444` là mã phản hồi riêng của Nginx để đóng kết nối. Tổ chức có thể chọn phản hồi khác theo kiến trúc, miễn là hostname không hợp lệ không được phục vụ nội dung nhạy cảm. Default TLS vhost vẫn cần chứng thư phù hợp với chính sách triển khai.

Với Apache, cần xác định virtual host mặc định cho từng cặp địa chỉ/cổng; thứ tự khai báo có thể ảnh hưởng host được chọn khi không có tên khớp. Một default vhost minh họa có thể từ chối truy cập:

```apache
<VirtualHost *:443>
    ServerName default.invalid
    SSLEngine on
    SSLCertificateFile /etc/ssl/certs/default.crt
    SSLCertificateKeyFile /etc/ssl/private/default.key
    <Location "/">
        Require all denied
    </Location>
</VirtualHost>
```

Đây là ví dụ cấu trúc, cần điều chỉnh theo phiên bản Apache, cách quản lý chứng thư và cấu hình hiện hữu. Không sao chép trực tiếp vào production mà chưa review và kiểm thử.

### Bước 6 — Kiểm tra ranh giới ứng dụng và tenant

Nếu nhiều hostname cùng phục vụ một ứng dụng, xác minh host được ánh xạ tới đúng tenant, dữ liệu và quyền. Thử nghiệm với tài khoản kiểm thử được cấp phép để bảo đảm thay đổi Host không làm lộ dữ liệu của tenant khác. Kiểm tra các luồng tạo URL tuyệt đối, redirect, email xác thực, liên kết đặt lại mật khẩu và cache.

Ứng dụng không nên lấy hostname tùy ý từ request để tạo liên kết bảo mật. Dùng danh sách hostname công khai đã cấu hình cho từng môi trường; nếu có proxy phía trước, chỉ chấp nhận forwarded header từ proxy đáng tin cậy. Cache cần phân biệt host/tenant trong cache key khi nội dung phụ thuộc hostname.

### Bước 7 — Đánh giá host cũ và tài nguyên không còn chủ sở hữu

Đối chiếu ngày thay đổi DNS, ngày hết hạn chứng thư, log truy cập, trạng thái backend và thông tin chủ sở hữu. Với hostname không có traffic, vẫn cần kiểm tra phụ thuộc theo lịch tác vụ, webhook, đối tác hoặc client cũ trước khi gỡ. Với tài nguyên cloud đã bị xóa, xử lý theo quy trình của nhà cung cấp để tránh dangling DNS.

Gán cho mỗi host một trạng thái và hành động: giữ lại, giới hạn truy cập, chuyển hướng, gỡ cấu hình, xóa DNS hoặc điều tra thêm. Mọi thao tác gỡ cần có chủ sở hữu xác nhận và kế hoạch rollback.

### Bước 8 — Khắc phục và xác minh lại

Ưu tiên theo mức độ phơi lộ, độ nhạy dữ liệu, khả năng truy cập công khai và mức chắc chắn của bằng chứng. Khắc phục có thể gồm gỡ host không cần thiết, thu hẹp alias, sửa DNS, đóng backend public, đặt default vhost an toàn, sửa quy tắc TLS, giới hạn admin route hoặc sửa cách ứng dụng tin cậy Host.

Sau thay đổi, lặp lại đúng phép kiểm tra đã phát hiện vấn đề: hostname hợp lệ phải đến đúng backend; hostname lạ phải bị từ chối; chứng thư đúng với SNI; Host không được phép không thể truy cập tenant hoặc nội dung khác; backend không thể bị truy cập vòng qua proxy. Kiểm tra log và giám sát sau triển khai để xác nhận không có tác động phụ.

## 6. Ví dụ tình huống

Một tổ chức có `portal.example.test` và `admin.example.test` cùng trỏ tới một load balancer. `portal` được công bố cho khách hàng; `admin` chỉ dành cho nhân viên qua VPN. Trong một lần rà soát, nhóm phát hiện thêm `old-admin.example.test` trong chứng thư cũ và cấu hình reverse proxy vẫn còn alias này. Host cũ trả về cùng backend quản trị, nhưng rule giới hạn mạng chỉ được áp dụng cho `admin.example.test`.

Nhóm xác minh phát hiện theo các bước:

1. Đối chiếu DNS, chứng thư, cấu hình proxy và CMDB; xác nhận `old-admin` không còn chủ sở hữu nghiệp vụ.
2. Kiểm tra log để tìm request gần đây và xác định host cũ có được client hoặc tích hợp nội bộ sử dụng không.
3. Kiểm tra rule truy cập theo từng hostname; xác nhận alias cũ bỏ qua giới hạn VPN.
4. Thông báo chủ sở hữu ứng dụng, lập kế hoạch gỡ alias và cập nhật DNS sau khi kiểm tra phụ thuộc.
5. Triển khai thay đổi, kiểm tra lại host cũ bị từ chối, host quản trị hợp lệ vẫn yêu cầu VPN và portal công khai vẫn hoạt động.
6. Cập nhật inventory, chứng thư và quy trình ngừng host để tránh alias cũ bị bỏ quên.

Phát hiện này là lỗi phân tách chính sách theo hostname. Chỉ xóa DNS sẽ chưa đủ nếu alias vẫn tồn tại trong proxy hoặc backend; cần kiểm tra toàn bộ chuỗi định tuyến.

## 7. Ghi nhận kết quả và ưu tiên rủi ro

| Mức ưu tiên | Ví dụ | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Host công khai truy cập được admin/backend nhạy cảm hoặc dữ liệu tenant khác | Giới hạn truy cập ngay, phối hợp chủ sở hữu, bảo toàn log và đánh giá khả năng truy cập dữ liệu |
| Cao | Default vhost hoặc hostname cũ làm lộ ứng dụng nội bộ; backend bỏ qua proxy bảo vệ | Chặn đường truy cập, sửa route/firewall và xác minh lại từ các điểm mạng liên quan |
| Trung bình | DNS/CNAME không còn chủ sở hữu, alias không được kiểm kê hoặc chứng thư không khớp | Xác minh phụ thuộc, phân công chủ sở hữu và gỡ/sửa theo kế hoạch có kiểm soát |
| Thấp | Metadata hoặc banner tiết lộ thông tin không nhạy cảm, không tạo đường truy cập bổ sung | Đưa vào backlog hardening và theo dõi thời hạn xử lý |

Mỗi phát hiện nên có hostname, địa chỉ/cổng, nguồn bằng chứng, thời điểm, request mẫu đã làm sạch, cấu hình liên quan, tác động, mức độ tin cậy, chủ sở hữu, khuyến nghị và kết quả retest. Không đưa cookie, token, dữ liệu cá nhân hoặc nội dung bí mật vào báo cáo.

## 8. Biện pháp duy trì an toàn

- Duy trì một inventory hostname có chủ sở hữu và ngày rà soát gần nhất.
- Đồng bộ thay đổi DNS, chứng thư, load balancer, reverse proxy và Ingress với quy trình quản lý thay đổi.
- Đặt default vhost từ chối an toàn cho từng listener; không dựa vào nội dung mặc định của nhà cung cấp.
- Giới hạn wildcard và alias; yêu cầu phê duyệt cho hostname mới và có thời hạn cho preview/staging.
- Kiểm tra định kỳ dangling DNS, CNAME tới tài nguyên đã xóa và hostname không có chủ sở hữu.
- Tự động đối chiếu DNS, chứng thư, cấu hình proxy và CMDB; cảnh báo khi xuất hiện host mới hoặc host biến mất khỏi nguồn quản lý.
- Chỉ tin cậy Host/forwarded header từ proxy được xác thực; dùng allowlist hostname trong ứng dụng.
- Giới hạn truy cập trực tiếp tới backend; buộc lưu lượng đi qua lớp bảo vệ đã thiết kế.
- Rà soát lại virtual host sau khi đổi domain, di chuyển cloud, thay load balancer, tách tenant hoặc ngừng dịch vụ.

## 9. Checklist rà soát

- [ ] Phạm vi domain, IP, cổng, môi trường và quyền kiểm thử đã được xác nhận.
- [ ] Inventory hostname được đối chiếu giữa DNS, chứng thư, proxy, load balancer, Ingress và CMDB.
- [ ] Mỗi hostname có chủ sở hữu, mục đích, backend và trạng thái vòng đời.
- [ ] A, AAAA, CNAME, wildcard và tài nguyên đích được xác minh.
- [ ] Default vhost từ chối hostname không hợp lệ và không để lộ nội dung.
- [ ] Host và SNI được kiểm tra riêng; chứng thư khớp hostname dự kiến.
- [ ] Alias, wildcard và route không tạo đường truy cập ngoài dự kiến.
- [ ] Backend, cổng quản trị, debug và metrics được giới hạn phù hợp.
- [ ] Ứng dụng chỉ tin cậy Host/forwarded header từ nguồn hợp lệ.
- [ ] Luồng tenant, redirect, URL nhạy cảm và cache được kiểm tra.
- [ ] Host cũ/dangling DNS có chủ sở hữu xử lý và kế hoạch gỡ an toàn.
- [ ] Các phát hiện đã được khắc phục, retest và cập nhật inventory.

## 10. Những sai lầm cần tránh

**Chỉ kiểm tra DNS.** DNS không thể hiện đầy đủ virtual host, alias, default server hoặc backend. Cần đối chiếu cấu hình proxy và phản hồi HTTP/TLS.

**Chỉ mở hostname chính trên trình duyệt.** Cách này bỏ qua host phụ, wildcard, hostname lạ và tình huống Host/SNI không khớp. Cần kiểm tra từng loại route trong phạm vi được phép.

**Cho rằng hostname không có traffic là có thể xóa ngay.** Nó có thể được dùng bởi webhook, tác vụ định kỳ hoặc tích hợp đối tác. Xác minh phụ thuộc và chủ sở hữu trước khi gỡ.

**Chỉ xóa bản ghi DNS.** Alias hoặc route có thể còn ở load balancer, proxy và backend; tài nguyên đích cũng có thể chưa được giải phóng an toàn. Rà soát toàn bộ chuỗi định tuyến.

**Tin cậy mọi Host header hoặc forwarded header.** Client có thể kiểm soát Host; forwarded header chỉ đáng tin khi được ghi bởi proxy đã xác thực và các header từ client đã được xử lý đúng.

**Dùng một default vhost để phục vụ mọi yêu cầu.** Cách này có thể làm lộ nội dung hoặc dẫn request tới ứng dụng không đúng. Default vhost cần có hành vi từ chối rõ ràng.

## 11. Tự kiểm tra

1. DNS, HTTP Host và TLS SNI khác nhau ở bước nào trong quá trình kết nối?
2. Vì sao inventory virtual host cần kết hợp DNS, chứng thư, cấu hình proxy và CMDB?
3. Một hostname không còn traffic nhưng vẫn trỏ tới tài nguyên cloud đã xóa cần được xử lý ra sao?
4. Làm thế nào để xác minh Host header không thể đưa request vào backend hoặc tenant ngoài dự kiến?
5. Những phép kiểm tra nào cần lặp lại sau khi sửa default vhost hoặc gỡ alias cũ?

## Kết luận

Virtual host quyết định hostname nào được phục vụ, chứng thư nào được trình bày và request đi tới backend nào. Rà soát hiệu quả cần đối chiếu inventory DNS, TLS và cấu hình định tuyến; kiểm tra Host, SNI, default vhost, alias, wildcard, backend và ranh giới tenant; sau đó khắc phục và retest toàn bộ đường truy cập liên quan. Duy trì chủ sở hữu cho từng hostname giúp giảm dịch vụ cũ, route ngoài dự kiến và khoảng trống trong quản lý bề mặt tấn công.
