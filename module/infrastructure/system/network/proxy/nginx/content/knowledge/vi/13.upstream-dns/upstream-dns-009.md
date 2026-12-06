# Chẩn đoán host not found, lỗi resolver và bản ghi DNS lỗi thời

Khi Nginx làm reverse proxy, phía sau chỉ thị **proxy_pass** hoặc một **upstream** thường là hostname thay vì IP cố định. Hostname cho phép thay đổi máy backend mà không sửa URL công khai, nhưng đồng thời đưa thêm một phụ thuộc vận hành: **Nginx phải phân giải đúng tên, tại đúng thời điểm, qua đúng DNS server và cập nhật địa chỉ khi bản ghi thay đổi**.

Ba sự cố dễ bị gom nhầm thành “DNS lỗi” là:

1. **host not found in upstream** khi Nginx đọc hoặc nạp cấu hình: hostname chưa phân giải được ở giai đoạn đó, khiến **nginx -t**, startup hoặc reload có thể thất bại.
2. **no resolver defined** hoặc **could not be resolved** khi proxy xử lý request: cấu hình cần phân giải tên **lúc chạy**, nhưng Nginx thiếu DNS resolver hoặc DNS trả lỗi.
3. **Bản ghi DNS đã đổi nhưng Nginx vẫn gọi IP cũ**: cấu hình đã phân giải tên tại thời điểm khởi động/reload, cache DNS chưa hết hạn, hoặc kết nối upstream còn được tái sử dụng.

Bài thuộc chương **DNS của upstream** của module **NETWORK_PROXY_NGINX**. Mục tiêu là phân biệt những cơ chế trên, sử dụng log và lệnh kiểm tra để xác định nguyên nhân, cấu hình upstream/DNS phù hợp, rồi kiểm chứng thay đổi một cách an toàn. Kiến thức này cần thiết khi vận hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging trước các backend.

## 1. Nginx cần DNS ở bước nào?

Hãy xét luồng:

~~~mermaid
flowchart LR
    C["Client<br/>https://api.example.test/v1/orders"] --> N["Nginx reverse proxy"]
    N --> R{"Cần phân giải<br/>api.service.internal?"}
    R --> DNS["DNS server nội bộ<br/>A / AAAA / TTL"]
    DNS --> R
    R --> U["Upstream IP:port<br/>10.20.0.11:8080"]
    U --> B["Backend API"]
~~~

Client dùng DNS để tìm IP công khai của **api.example.test**, nhưng Nginx có thể phải dùng một **hệ thống phân giải khác** để tìm IP nội bộ của **api.service.internal**. Hai tên, hai thời điểm phân giải và hai tập DNS server không nhất thiết giống nhau.

| Bước | Thành phần hỏi DNS | Tên được hỏi | Tại sao? |
| --- | --- | --- | --- |
| Client truy cập API | Hệ điều hành/trình duyệt/client | api.example.test | Tìm địa chỉ public/CDN/load balancer |
| Nginx nạp cấu hình upstream tên tĩnh | Hệ thống phân giải của môi trường Nginx | api.service.internal | Biết IP peer để kết nối |
| Nginx dùng cơ chế phân giải runtime | Resolver được khai báo/phù hợp ở Nginx | api.service.internal | Lấy hoặc làm mới IP khi xử lý request |
| Backend gọi dependency | Resolver của backend/SDK | db.service.internal | Tìm dịch vụ tiếp theo, không do Nginx trực tiếp quyết định |

**Tên DNS của client và tên DNS của upstream là hai vấn đề riêng.** Browser mở được https://api.example.test không chứng minh Nginx có thể tìm api.service.internal. Ngược lại, dig api.service.internal thành công trong máy quản trị không chứng minh tiến trình Nginx trong container/pod khác dùng cùng DNS.

### 1.1. DNS không kiểm tra backend khỏe

Một câu trả lời DNS thành công chỉ cho biết tên tương ứng với một hoặc nhiều địa chỉ, không bảo đảm:

- IP đang có process lắng nghe đúng cổng.
- Firewall/security group cho phép Nginx kết nối.
- Backend trả đúng HTTP route, có đủ worker hoặc kết nối database.
- Backend còn sẵn sàng nhận request sau khi DNS đổi.
- Chứng chỉ TLS của upstream hợp lệ theo hostname mà Nginx xác minh.

Vì vậy phải tách **phân giải DNS**, **kết nối TCP/TLS** và **kết quả HTTP** trong quy trình chẩn đoán.

## 2. Hai cách phân giải hostname rất dễ nhầm lẫn

Trong Nginx HTTP proxy, cách khai báo đích quyết định **khi nào hostname được phân giải**.

### 2.1. Tên tĩnh trong proxy_pass hoặc server upstream

Ví dụ đơn giản:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api.service.internal:8080;
    }
}
~~~

Hoặc dùng nhóm upstream:

~~~nginx
upstream api_pool {
    server api.service.internal:8080;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Trong cấu hình **hostname tĩnh** như trên, Nginx thường phân giải tên khi đọc/nạp cấu hình (qua cơ chế hệ thống ở môi trường chạy). Các địa chỉ thu được được đưa vào cấu hình upstream đang hoạt động. **Không nên giả định Nginx tự tra lại DNS mỗi khi TTL hết hạn** chỉ vì hostname được viết trong upstream.

Nếu IP của api.service.internal thay đổi từ **10.20.0.11** sang **10.20.0.22**, cấu hình tên tĩnh có thể vẫn dùng IP đã phân giải lúc khởi động/reload cho đến khi có cơ chế cập nhật thích hợp, chẳng hạn nạp lại cấu hình thành công.

**Quan trọng:** viết thêm một dòng **resolver** trong http **không tự động** biến mọi server hostname tĩnh thành tự động cập nhật DNS. Muốn phân giải runtime cần dùng đúng cơ chế hỗ trợ, chẳng hạn **proxy_pass có biến** hoặc **server ... resolve** ở bản Nginx hỗ trợ.

### 2.2. Tên được dùng qua biến trong proxy_pass

Ví dụ:

~~~nginx
# Các chỉ thị được đặt trong đúng ngữ cảnh http/server/location.
resolver 10.0.0.53 valid=30s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $backend_host api.service.internal;
        proxy_pass http://$backend_host:8080$request_uri;
        proxy_set_header Host api.service.internal;
    }
}
~~~

Trong ví dụ này, **$backend_host** là biến. Khi cần tìm IP cho tên đó ở runtime, Nginx dùng **resolver** được chỉ định, thay vì chỉ dùng kết quả phân giải tĩnh từ lúc nạp cấu hình. **10.0.0.53** chỉ là địa chỉ DNS nội bộ minh họa; phải thay bằng DNS có thật, truy cập được từ môi trường Nginx.

**$request_uri** giữ URI do client gửi, gồm query string. Dùng biến trong proxy_pass làm quy tắc xử lý URI khác cấu hình proxy_pass tĩnh có/không dấu slash cuối; vì thế ví dụ chuyển URI gốc một cách tường minh. Nếu phía Nginx có rewrite URI và bạn muốn chuyển URI **đã thay đổi** thay vì URI gốc, phải thiết kế cách ghép URI tương ứng, không sao chép mù quáng mẫu này.

Nếu không có resolver runtime phù hợp, request có thể thất bại với log **no resolver defined to resolve**. Nếu có resolver nhưng DNS không trả được địa chỉ, lỗi sẽ là một nhóm khác, ví dụ **could not be resolved** hoặc timeout DNS.

### 2.3. Dynamic DNS trong upstream group

Một số phiên bản/bản phân phối Nginx hỗ trợ tham số **resolve** cho upstream server, kết hợp **shared memory zone** và **resolver** để theo dõi thay đổi địa chỉ theo DNS:

~~~nginx
# Chỉ dùng nếu phiên bản/build Nginx hỗ trợ server ... resolve.
# Đặt trong ngữ cảnh http.
resolver 10.0.0.53 valid=15s ipv6=off;
resolver_timeout 3s;

upstream api_dynamic {
    zone api_dynamic 64k;
    server api.service.internal:8080 resolve;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_dynamic;
    }
}
~~~

**Kiểm tra phiên bản và edition trước khi sử dụng.** Tính năng **server ... resolve** trong upstream từng có các giới hạn theo edition/phiên bản và đã thay đổi theo các bản phát hành. Không kết luận cấu hình trên chạy được trên bản Nginx bất kỳ. Nếu **nginx -t** báo **invalid parameter "resolve"**, **unknown directive** hoặc lỗi liên quan đến **zone**, cần xem khả năng hỗ trợ của bản cài và chọn phương án khác; không tự thêm các chỉ thị không được hỗ trợ.

Ưu điểm khi có hỗ trợ là có thể duy trì một upstream group có nhiều peer và theo dõi thay đổi DNS. Cần chú ý version, resolver, shared zone, TTL, khả năng tìm nhiều IP và tình trạng các peer đang hoạt động.

## 3. Đọc thông báo lỗi: ở bước nào, lỗi thuộc loại nào?

| Dấu hiệu | Thời điểm thường thấy | Ý nghĩa ban đầu | Hướng kiểm tra |
| --- | --- | --- | --- |
| **host not found in upstream** | **nginx -t**, startup/reload | Tên tĩnh không phân giải được khi Nginx nạp cấu hình | DNS của môi trường Nginx, hostname, search domain |
| **no resolver defined to resolve ...** | Khi xử lý request dùng phân giải runtime | Nginx cần DNS runtime nhưng chưa có resolver phù hợp | Biến trong proxy_pass, chỉ thị resolver |
| **... could not be resolved (3: Host not found)** | Khi phân giải runtime | Resolver đã trả lỗi không tìm thấy tên, ví dụ NXDOMAIN | Tên/FQDN, DNS zone và record |
| **resolver timed out / could not be resolved ...** | Khi DNS runtime không phản hồi | DNS không đáp ứng đúng thời hạn hoặc mạng tới DNS lỗi | DNS IP/port, route, NetworkPolicy, resolver_timeout |
| **connect() failed ... while connecting to upstream** | Sau khi đã có IP | Không thiết lập được kết nối tới backend tại IP:port | Process, cổng, firewall, IP stale |
| **upstream timed out ...** | Sau khi chọn upstream hoặc trong trao đổi dữ liệu | Kết nối/đọc/ghi upstream không hoàn tất đúng hạn | Timeout, backend saturation, mạng, không chỉ DNS |
| **no live upstreams** | Khi request cần peer nhưng không có peer đủ điều kiện | Nhóm upstream không có server khả dụng theo trạng thái hiện tại | max_fails, fail_timeout, upstream membership, health |

Các đoạn log ở đây mang tính **minh họa mẫu thông báo**, không phải đầu ra bắt buộc giống từng ký tự ở mọi phiên bản Nginx. Luôn đọc nguyên dòng **error log**, gồm giai đoạn **while connecting to upstream** và IP/hostname được đề cập.

### 3.1. Host not found thường ngăn tải cấu hình

Ví dụ:

~~~text
nginx: [emerg] host not found in upstream "api.service.internal:8080"
nginx: configuration file ... test failed
~~~

Nếu cấu hình có server tên tĩnh chưa phân giải được, **nginx -t** hoặc startup có thể thất bại. Khi reload không thành công, tiến trình Nginx đang chạy có thể **tiếp tục phục vụ bằng cấu hình cũ**, nên hiện tượng “reload báo lỗi nhưng website vẫn chạy” là có thể xảy ra. Đó không phải bằng chứng cấu hình mới đã được áp dụng.

Các nguyên nhân thường gặp: gõ sai hostname, record chưa tồn tại, DNS nội bộ không hoạt động, Nginx ở sai namespace/container, thiếu search suffix hoặc DNS trả tạm thời SERVFAIL.

### 3.2. No resolver defined là lỗi cấu hình runtime, không phải NXDOMAIN

Ví dụ:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $target api.service.internal;
        proxy_pass http://$target:8080$request_uri;
    }
}
~~~

Nếu Nginx cần phân giải hostname qua biến ở runtime mà không có DNS resolver phù hợp, error log có thể báo:

~~~text
no resolver defined to resolve api.service.internal
~~~

**Khắc phục trọng tâm:** thêm **resolver** chỉ đến DNS đúng của môi trường, thay vì chỉ chờ record xuất hiện. Tuy nhiên, nếu tên biến khớp một upstream group đã khai báo, hành vi lookup có thể khác; phải nhìn toàn cấu hình và đường đi cụ thể.

### 3.3. Could not be resolved cho thấy resolver đã được sử dụng

Ví dụ:

~~~text
api.service.internal could not be resolved (3: Host not found)
~~~

Khác với **no resolver defined**, ở đây Nginx đã có cơ chế hỏi DNS nhưng không nhận được câu trả lời địa chỉ hợp lệ. Mã **3** trong dạng log Nginx thường liên quan đến **Host not found** của resolver. Có thể là tên không tồn tại, record chưa được tạo hoặc DNS server đang thấy zone khác với môi trường bạn tưởng.

Nếu DNS trả **SERVFAIL** hay việc gửi query thất bại/timeout, cách sửa là điều tra DNS/network, không nhất thiết sửa spelling của hostname. Không gộp mọi **could not be resolved** thành NXDOMAIN.

## 4. DNS record nào quyết định IP upstream?

DNS cung cấp nhiều kiểu bản ghi và metadata khác nhau:

| Bản ghi/thuộc tính | Vai trò thường gặp | Điều cần lưu ý khi dùng Nginx |
| --- | --- | --- |
| **A** | Hostname → IPv4 | IP có thể bị thay khi backend triển khai lại |
| **AAAA** | Hostname → IPv6 | Nginx có thể thử IPv6 nếu DNS trả AAAA và đường mạng có hỗ trợ |
| **CNAME** | Alias sang tên khác | Phân giải phải theo chuỗi tới record địa chỉ hợp lệ |
| **SRV** | Thông tin service discovery gồm target/port/priority/weight | Không phải mọi cách khai báo proxy_pass hoặc upstream tự sử dụng SRV |
| **TTL** | Gợi ý thời gian cache bản ghi hợp lệ | Cache thực tế còn phụ thuộc loại phân giải của Nginx và các cache trung gian |
| **NXDOMAIN** | DNS báo tên không tồn tại | Khác với record có IP nhưng backend không khỏe |
| **SERVFAIL** | DNS server không xử lý thành công truy vấn | Có thể là lỗi resolver/zone/network tạm thời |
| **NODATA** | Tên tồn tại nhưng không có loại record được hỏi | Ví dụ chỉ có A mà client đang hỏi AAAA |

Nginx thường dùng **địa chỉ A/AAAA** để kết nối TCP tới upstream HTTP. Nếu service discovery của hệ thống dùng SRV, cần xác nhận tính năng upstream/SRV được hỗ trợ đúng phiên bản và cấu hình; không suy rằng ghi một hostname là Nginx tự hiểu port, priority và weight trong SRV.

### 4.1. Một tên có nhiều A/AAAA không đồng nghĩa một peer

Một DNS answer có thể gồm:

~~~text
api.service.internal.  20  IN A  10.20.0.11
api.service.internal.  20  IN A  10.20.0.12
api.service.internal.  20  IN A  10.20.0.13
~~~

Nginx có thể sử dụng nhiều địa chỉ được phân giải cho một hostname, nhưng cách tạo/cập nhật peers và phân phối phụ thuộc cơ chế **tĩnh**, **runtime qua biến**, **upstream resolve**, thuật toán và phiên bản. Không nên khẳng định ba IP sẽ luôn tương ứng ba server với health/failover behavior giống một upstream group được quản lý rõ ràng.

Một lỗi thực tế là chỉ một IP trong tập record đã hết hạn hoặc ứng dụng không còn lắng nghe, tạo hiện tượng request **lúc thành công, lúc 502**. Cần kiểm tra **tất cả địa chỉ** DNS trả về và đối chiếu với **$upstream_addr** trong access log.

## 5. Quy trình chẩn đoán có thứ tự: DNS → TCP → TLS → HTTP

Trước khi thay resolver hoặc reload hàng loạt, ghi lại **một request lỗi cụ thể** và đi theo các bước:

1. **Nhận diện điểm lỗi:** Nginx không khởi động, reload thất bại, hay request đang chạy trả 502/504?
2. **Tìm đúng hostname upstream:** từ proxy_pass/upstream tương ứng với **server_name + location** mà request thực sự khớp.
3. **Xác định kiểu phân giải:** tên tĩnh tại load, tên qua biến lúc runtime hay upstream có resolve.
4. **Kiểm tra trong đúng môi trường chạy Nginx:** host OS, container hoặc pod/namespace tương ứng; không lấy kết quả laptop làm bằng chứng.
5. **Xác minh DNS server và câu trả lời:** phân biệt A, AAAA, CNAME, NXDOMAIN, SERVFAIL, timeout; so sánh DNS được hỏi.
6. **Kiểm tra IP:port đã được chọn:** network route/firewall, backend listener, readiness, TLS và hostname certificate.
7. **Đối chiếu cache/thời điểm đổi DNS:** TTL, valid, lần reload thành công, keepalive, nhiều Nginx instances.
8. **Áp dụng sửa đổi nhỏ nhất và kiểm chứng lại:** nginx -t trước reload; so sánh log, upstream IP thực và HTTP status.

### 5.1. Cần đặt câu hỏi “lỗi xảy ra ở đâu?”

~~~mermaid
flowchart TD
    A["Nginx không proxy được tới backend"] --> B{"nginx -t / reload lỗi?"}
    B -->|"Có"| C["Xem host not found lúc nạp cấu hình"]
    C --> D["Kiểm tra DNS của môi trường Nginx<br/>hoặc cách dùng hostname tĩnh"]
    B -->|"Không"| E{"Error log nói no resolver defined?"}
    E -->|"Có"| F["Thiếu resolver runtime<br/>trong ngữ cảnh thích hợp"]
    E -->|"Không"| G{"could not be resolved<br/>hoặc resolver timeout?"}
    G -->|"Có"| H["Kiểm tra DNS server, record,<br/>response, network, TTL"]
    G -->|"Không"| I["Đã có upstream IP<br/>Kiểm tra TCP/TLS/HTTP và peer health"]
~~~

Không gỡ bỏ bảo vệ TLS hoặc nới firewall chỉ vì thấy 502 khi chưa biết lỗi thực sự nằm ở DNS hay chặng kết nối.

## 6. Kiểm tra DNS đúng nơi, đúng server

Giả sử hostname cần kiểm tra là **api.service.internal**, resolver dự kiến là **10.0.0.53** và backend chạy port **8080**. Thay các giá trị này theo môi trường của bạn.

### 6.1. Kiểm tra trình phân giải của hệ điều hành

Trên Linux:

~~~bash
# Kết quả tra cứu theo cấu hình NSS của môi trường đang chạy lệnh.
getent ahosts api.service.internal

# Nếu có công cụ DNS:
dig api.service.internal A
dig api.service.internal AAAA
~~~

**getent** có thể sử dụng /etc/hosts, NSS và các nguồn khác theo cấu hình OS; **dig** hỏi DNS theo các thiết lập DNS client (không đại diện mọi quy tắc NSS). Vì vậy **getent thành công nhưng dig không thành công** không nhất thiết mâu thuẫn: có thể tên chỉ tồn tại trong /etc/hosts hoặc các nguồn NSS khác.

Ngược lại, nếu **proxy_pass dùng biến và Nginx resolver runtime**, việc sửa **/etc/hosts** có thể **không giúp**, vì cơ chế resolver đó không nhất thiết đọc /etc/hosts. Cần đặt bản ghi trong DNS mà Nginx thật sự hỏi, hoặc dùng một chiến lược đích tĩnh thích hợp.

### 6.2. Hỏi đích danh DNS server

~~~bash
# Chỉ truy vấn, không tạo hay sửa bản ghi.
dig @10.0.0.53 api.service.internal A
dig @10.0.0.53 api.service.internal AAAA
dig @10.0.0.53 api.service.internal CNAME

# Chỉ để kiểm tra thời gian phản hồi và phần answer/TTL:
dig @10.0.0.53 api.service.internal A +noall +answer
~~~

Khi **dig @10.0.0.53** thành công còn **dig** mặc định thất bại, có thể OS đang dùng DNS server khác, hoặc DNS search path và network có khác biệt. Khi câu trả lời trả nhiều IP, phải xác nhận từng IP còn phục vụ ứng dụng đúng cổng.

**TTL thấy trong dig** là TTL ở tầng resolver đang được hỏi, có thể đã bị giảm theo thời gian cache. Không lấy một con số TTL này để suy ra chắc chắn bản Nginx đang chạy sẽ chuyển sang IP mới trong từng giây; trước tiên phải biết cơ chế phân giải Nginx đang dùng.

### 6.3. Kiểm tra file cấu hình phân giải và version

~~~bash
# Trong đúng môi trường Nginx đang chạy.
cat /etc/resolv.conf

# Kiểm tra phiên bản/module và cấu hình Nginx hiệu lực.
nginx -V
sudo nginx -T
~~~

**nginx -T** in cấu hình và có thể chứa đường dẫn/giá trị nhạy cảm; chỉ dùng khi có quyền phù hợp và không đăng nguyên output vào hệ thống công khai. Trình bày cấu hình thực tế phải che bí mật.

**/etc/resolv.conf** cho biết cách resolver của OS hoặc công cụ thông thường hoạt động, **không chứng minh** Nginx resolver runtime đã dùng cùng DNS nếu cấu hình Nginx có **resolver ...** riêng.

### 6.4. Container và Kubernetes

Nếu Nginx chạy trong container hoặc pod, hãy kiểm tra **bên trong chính môi trường đó**:

~~~bash
# Ví dụ sau cần thay tên container / namespace / pod theo môi trường.
docker exec nginx-proxy cat /etc/resolv.conf
docker exec nginx-proxy getent ahosts api.service.internal

kubectl exec -n app-space nginx-pod -- cat /etc/resolv.conf
kubectl exec -n app-space nginx-pod -- getent ahosts api.service.internal
~~~

Không phải image nào cũng có **getent**, **dig** hoặc shell đầy đủ; khi không có, có thể dùng công cụ debug pod/container được quản trị cho phép thay vì cài thêm gói tùy tiện lên production.

Trong Docker user-defined network, địa chỉ **127.0.0.11** thường là embedded DNS của Docker **trong container**, nhưng **không phải DNS mặc định hợp lệ của mọi máy hoặc Kubernetes pod**. Trong Kubernetes, DNS của cluster được cung cấp theo cấu hình pod, thường là một địa chỉ service DNS nội bộ và search domains. Không sao chép một IP CoreDNS cố định từ tài liệu mạng khác vào config thật.

Một địa chỉ dạng **127.0.0.53** có thể là local stub resolver trên máy host; bên trong container, **127.0.0.53** lại trỏ về loopback của **container**, không tự động tới dịch vụ DNS trên host. Cần xác minh đường mạng thật thay vì dựa vào số 127.*.

## 7. Lỗi host not found khi nạp cấu hình

### 7.1. Kịch bản

Nginx có cấu hình:

~~~nginx
upstream api_pool {
    server api.service.internal:8080;
}
~~~

Khi chạy **nginx -t**, báo:

~~~text
host not found in upstream "api.service.internal:8080"
~~~

Vì hostname tĩnh cần được phân giải ở lúc nạp, Nginx không thể chuẩn bị upstream peer theo cấu hình mới. Những việc nên làm:

- Kiểm tra tên viết chính xác, có thuộc miền nội bộ đúng không.
- Kiểm tra dịch vụ DNS đã sẵn sàng **trước thời điểm Nginx khởi động** hay chưa.
- Chạy getent/dig **tại host/pod của Nginx**, không chỉ trên máy quản trị.
- Nếu hệ thống dựa vào search domain, thử **tên đầy đủ (FQDN)**.
- Nếu muốn backend thay IP mà không reload, xem một cách cấu hình DNS runtime được phiên bản Nginx hỗ trợ.
- Nếu đây là hostname chỉ có sau khi một service khác khởi động, thiết kế thứ tự triển khai hoặc service discovery phù hợp; không dựa vào retry vô hạn của master process.

### 7.2. Vì sao reload không áp dụng cấu hình mới?

Quy trình triển khai nên là:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Chỉ reload khi test hợp lệ. Nếu Nginx không phân giải được hostname tĩnh ở thời điểm kiểm tra/reload, cấu hình mới có thể bị từ chối và **cấu hình đang hoạt động vẫn là bản cũ**. Hãy theo dõi error log và thời điểm reload thành công, không dựa vào việc process vẫn đang nghe cổng để khẳng định DNS mới đã được áp dụng.

Nếu **Nginx không thể khởi động lần đầu**, không có cấu hình cũ để tiếp tục phục vụ; tình trạng nghiêm trọng hơn so với reload thất bại trên instance đang chạy.

### 7.3. Không “khắc phục” bằng cách gán đại IP

Một biện pháp tình thế có thể là ghi IP tĩnh vào upstream, nhưng sẽ **đánh đổi tự động cập nhật service discovery** và có thể kết nối nhầm backend khi triển khai lại. Chỉ dùng nếu có hợp đồng IP ổn định, kế hoạch rollback và kiểm chứng network/TLS.

## 8. Lỗi resolver khi xử lý request

### 8.1. Thiếu resolver

Một proxy_pass chứa hostname qua biến:

~~~nginx
server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $service_name api.service.internal;
        proxy_pass http://$service_name:8080$request_uri;
    }
}
~~~

Nếu không có resolver runtime phù hợp, Nginx có thể trả **502 Bad Gateway** và ghi **no resolver defined to resolve api.service.internal**.

Phương án cấu hình minh họa:

~~~nginx
# Đặt trong http (hoặc server/location phù hợp với phiên bản).
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $service_name api.service.internal;
        proxy_pass http://$service_name:8080$request_uri;
        proxy_set_header Host api.service.internal;
    }
}
~~~

**resolver 10.0.0.53** chỉ hữu ích khi đó là DNS server tin cậy, tồn tại và truy cập được từ **Nginx đang chạy**. Bổ sung resolver không sửa được hostname sai hoặc record NXDOMAIN.

### 8.2. DNS không trả record hoặc trả SERVFAIL

Khi resolver tồn tại nhưng trả NXDOMAIN, NODATA, SERVFAIL hoặc timeout, cần phân tích bản ghi và đường mạng:

~~~text
Client gọi /api/orders
   -> Nginx cần phân giải api.service.internal
   -> DNS trả lỗi / không phản hồi
   -> Nginx không có IP hợp lệ để kết nối upstream
   -> Có thể trả 502 và ghi chi tiết vào error log
~~~

Đừng tự tăng **proxy_read_timeout** chỉ vì Nginx trả 502 khi phân giải hostname: **proxy_read_timeout** dùng khi đọc response từ upstream, không phải timeout của truy vấn DNS. Với DNS runtime, **resolver_timeout** mới liên quan trực tiếp đến thời gian chờ resolver, còn lỗi tên không tồn tại phải được sửa trong DNS.

### 8.3. IPv6 và AAAA ngoài ý muốn

Nếu DNS trả cả A và AAAA nhưng môi trường Nginx không có tuyến IPv6 thích hợp, một số lựa chọn kết nối có thể thất bại dù IPv4 còn khỏe. Ví dụ:

~~~nginx
resolver 10.0.0.53 valid=20s ipv6=off;
~~~

**ipv6=off** yêu cầu Nginx runtime resolver không dùng truy vấn AAAA theo cơ chế của nó. Đây có thể là giải pháp tạm **khi hạ tầng được chủ đích triển khai IPv4-only**, nhưng không nên dùng để che cấu hình IPv6 sai của một hệ thống cần IPv6. Với tên tĩnh qua phân giải hệ điều hành, hãy kiểm tra địa chỉ thực tế được nạp và khả năng kết nối IPv6, không suy rằng tùy chọn resolver runtime tự tác động mọi kiểu phân giải.

## 9. Bản ghi DNS đã đổi, vì sao Nginx còn dùng IP cũ?

Đây là trường hợp quan trọng nhất khi sử dụng service discovery, container hoặc autoscaling.

### 9.1. Kịch bản IP cũ

~~~text
10:00  DNS api.service.internal -> 10.20.0.11 (backend A)
10:05  Nginx load cấu hình tên tĩnh, chọn 10.20.0.11
10:15  Backend A được thay bằng B: 10.20.0.22
10:16  DNS api.service.internal -> 10.20.0.22
10:17  dig thấy 10.20.0.22, nhưng Nginx vẫn kết nối 10.20.0.11
~~~

Ở cấu hình upstream tĩnh, đây có thể là **hành vi bình thường**: Nginx vẫn giữ peer được phân giải tại lần load trước. **TTL=10s không buộc upstream tĩnh tự hỏi DNS sau 10 giây.**

~~~mermaid
sequenceDiagram
    participant DNS as DNS nội bộ
    participant N as Nginx static upstream
    participant A as Backend A (IP cũ)
    participant B as Backend B (IP mới)
    N->>DNS: Lookup khi load config
    DNS-->>N: A = 10.20.0.11
    Note over DNS,B: DNS đổi: A = 10.20.0.22
    N->>A: Vẫn thử IP cũ từ config đang chạy
    Note over N: TTL DNS không tự refresh upstream tĩnh
    N->>DNS: Lookup lại khi reload config hợp lệ
    DNS-->>N: A = 10.20.0.22
    N->>B: Kết nối IP mới sau khi áp dụng config
~~~

### 9.2. Với DNS runtime, TTL và valid vẫn quan trọng

Nếu dùng resolver runtime, Nginx có thể cache kết quả theo thời gian hiệu lực từ DNS. Tham số:

~~~nginx
resolver 10.0.0.53 valid=15s;
~~~

cho phép **ghi đè thời gian hiệu lực cache** trong resolver Nginx thành mức cấu hình. Nó **không** tạo khả năng tự cập nhật cho những upstream tĩnh không sử dụng cơ chế phân giải runtime. TTL/valid càng ngắn có thể làm đổi IP sớm hơn trong mô hình runtime nhưng tăng tải DNS và sự phụ thuộc vào độ ổn định của DNS server.

Đừng chọn **valid=1s** trên toàn bộ proxy chỉ để sửa một sự cố đơn lẻ; phải cân nhắc request rate, số Nginx instances, số hostname, độ ổn định DNS và độ dài giai đoạn thay pod/server.

### 9.3. Cache DNS có nhiều tầng

Một câu trả lời có thể nằm trong:

- Authoritative DNS/zone của dịch vụ.
- Cache của DNS recursive resolver mà Nginx truy vấn.
- Cache DNS của OS/NSS trong một số đường phân giải.
- Cache runtime resolver của Nginx, nếu đang sử dụng.
- Trạng thái upstream peer đã nạp từ cấu hình tĩnh.

Thay record ở authoritative DNS **không đồng nghĩa** tất cả Nginx instances thấy IP mới ngay. Muốn chứng minh nguồn stale, hãy hỏi lần lượt DNS được Nginx dùng, đối chiếu thời điểm lookup và **IP upstream thực tế trong log**.

### 9.4. Keepalive và kết nối đã thiết lập

Khi upstream keepalive bật, Nginx có thể tái sử dụng một kết nối tới peer cũ trong một khoảng thời gian. Ngay cả khi resolver runtime đã thấy địa chỉ mới, **kết nối TCP đã thiết lập không thể tự chuyển sang IP mới giữa chừng**. Thay DNS thường ảnh hưởng các **kết nối mới**, còn request đang thực thi hoặc connection pool cũ phải kết thúc theo vòng đời và chính sách phù hợp.

Đặc biệt, WebSocket/gRPC streaming là các phiên dài: đổi DNS hoặc reload không tự “di chuyển” một phiên đang phục vụ sang backend khác. Cần thiết kế draining, reconnect/resume hoặc session recovery.

## 10. Cấu hình tham khảo theo đặc tính dịch vụ

### 10.1. Trường hợp A: upstream dùng IP ổn định

~~~nginx
upstream api_pool {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Phù hợp khi các địa chỉ peer được kiểm soát ổn định hoặc triển khai chủ động cập nhật cấu hình. Không phụ thuộc DNS cho việc chọn IP tại runtime, nhưng **phải có quy trình thay peer** khi backend mới được tạo.

### 10.2. Trường hợp B: runtime DNS qua hostname cố định và biến

~~~nginx
# Ví dụ trong http { ... }.
resolver 10.0.0.53 valid=20s ipv6=off;
resolver_timeout 3s;

server {
    listen 80;
    server_name edge.example.test;

    location /api/ {
        set $fixed_backend api.service.internal;

        # Chuyển URI client và query string nguyên gốc.
        proxy_pass http://$fixed_backend:8080$request_uri;
        proxy_set_header Host api.service.internal;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

Phù hợp khi tên có thể đổi IP và bản Nginx chưa/không sử dụng **server ... resolve** trong upstream. Vì proxy_pass dùng biến có quy tắc URI riêng, phải kiểm thử request path và query string. Nếu muốn loại bỏ prefix **/api/** ở proxy trước khi gửi backend, cần thiết kế URI đích cụ thể, không chỉ thêm một dấu slash tùy ý.

**Bảo mật:** giá trị **$fixed_backend** trong ví dụ do cấu hình quyết định, không lấy từ query/header của client. Nếu cho user quyết định hostname/IP đích mà không kiểm soát, Nginx có thể bị biến thành SSRF/open proxy để truy cập dịch vụ nội bộ.

### 10.3. Trường hợp C: nhóm upstream cập nhật theo DNS

~~~nginx
# Chỉ chạy trên phiên bản/edition có hỗ trợ cú pháp này.
resolver 10.0.0.53 valid=20s;
resolver_timeout 3s;

upstream api_pool_dynamic {
    zone api_pool_dynamic 64k;
    server api.service.internal:8080 resolve;
}

server {
    listen 80;
    server_name edge.example.test;
    location /api/ {
        proxy_pass http://api_pool_dynamic;
    }
}
~~~

Ưu điểm là định tuyến thông qua một upstream group đồng thời có thể làm mới DNS khi chức năng được hỗ trợ đúng. Trước triển khai cần xác nhận module/version, resolver phù hợp, cách xử lý A/AAAA và các peer đang rời cụm; dùng **nginx -t** như bước kiểm tra kỹ thuật, nhưng vẫn cần thử việc **đổi DNS thực tế** trong môi trường staging.

### 10.4. Trường hợp D: Kubernetes Service có ClusterIP

Giả sử Nginx nằm trong Kubernetes và proxy đến Service:

~~~text
api-svc.app-space.svc.cluster.local -> ClusterIP ổn định
ClusterIP -> Pods backend có thể thay đổi IP trong rollout
~~~

Nếu Nginx kết nối qua **ClusterIP ổn định**, IP pod thay đổi không nhất thiết làm hostname Service đổi IP; cơ chế Service/kube-proxy hoặc data plane chuyển tiếp traffic đến pod mới. Khi đó **nỗi lo stale pod IP** thường phải xét ở Service/endpoints, không phải lúc nào cũng nằm ở Nginx DNS cache.

Ngược lại, với **headless Service** hoặc DNS trực tiếp trả pod IP, tập địa chỉ A/AAAA có thể thay đổi khi pod được tạo/hủy. Nếu Nginx phân giải tĩnh lúc load config, nguy cơ giữ IP pod cũ rõ hơn; cần thiết kế runtime discovery hoặc cơ chế cập nhật cấu hình phù hợp.

Đừng gắn một Cluster DNS IP vào mọi manifest. Hãy xem **/etc/resolv.conf của pod** và chính sách DNS của cluster, rồi quyết định resolver nào Nginx cần dùng.

## 11. Tách lỗi DNS khỏi 502, 504, 404 và lỗi HTTPS

| Client quan sát | Có thể liên quan đến DNS không? | Điều phải kiểm tra thêm |
| --- | --- | --- |
| **502 Bad Gateway** | Có: runtime DNS không tìm được IP; cũng có thể lỗi TCP/protocol upstream | Error log, resolver, $upstream_addr, kết nối backend |
| **504 Gateway Timeout** | Có thể gián tiếp ở tầng dịch vụ, nhưng thường liên quan timeout kết nối/đọc upstream | proxy_connect_timeout/proxy_read_timeout, đường mạng, DB |
| **404 Not Found** | Thường không trực tiếp là lỗi DNS | Backend route, URI rewrite, location, vhost |
| **503 Service Unavailable** | Có thể do upstream không có peer khả dụng hoặc một backend trả 503 | Phân biệt mã Nginx tạo và upstream status, readiness |
| **TLS certificate error** | DNS có thể trỏ tới IP không đúng, nhưng chứng chỉ/SNI/CA cũng có thể sai | Tên hostname TLS, cert, proxy_ssl_* và cổng |
| **Timeout ở client** | Rất nhiều nguyên nhân: mạng, LB, Nginx, backend, DNS | Trace end-to-end, error log, deadline |

Nếu **dig trả IP mới** nhưng **$upstream_addr vẫn là IP cũ**, nghi ngờ cơ chế phân giải/caching của Nginx. Nếu **$upstream_addr là IP mới** nhưng Nginx trả 502 với **connect() failed**, DNS có thể đã làm đúng việc và lỗi nằm ở backend/cổng/firewall.

### 11.1. Kiểm tra TCP và HTTP theo IP mà không đánh đồng với DNS

Khi cần kiểm tra từng IP backend trong môi trường được phép:

~~~bash
# Chỉ dành cho backend HTTP test và địa chỉ thật do bạn quản lý.
curl -v --connect-timeout 3 http://10.20.0.11:8080/health

# Bỏ qua DNS ở phía curl khi kiểm tra một tên cụ thể với IP xác định.
curl -v --resolve api.service.internal:8080:10.20.0.11 \
  http://api.service.internal:8080/health
~~~

**--resolve** kiểm soát tên/IP ở **curl client**, giữ Host của URL tương ứng; nó **không ép Nginx đang chạy dùng IP đó**. Để xác định Nginx thật sự kết nối IP nào, dùng access/error log của Nginx hoặc quan sát kết nối upstream.

Với HTTPS upstream, phải giữ kiểm tra TLS certificate và SNI phù hợp; không dùng **-k** như giải pháp vận hành. DNS đúng nhưng backend trả chứng chỉ sai vẫn là lỗi độc lập cần sửa.

## 12. Logging và quan sát upstream IP thực tế

Muốn chứng minh Nginx dùng IP cũ, phải có **dữ liệu ở phía Nginx**, không chỉ ảnh chụp output dig.

Ví dụ trong **http**:

~~~nginx
log_format upstream_dns_trace
    'rid="$request_id" '
    'host="$host" request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/upstream-dns.log upstream_dns_trace;
error_log /var/log/nginx/upstream-dns-error.log warn;
~~~

Giải thích:

- **$upstream_addr**: IP:port được Nginx liên hệ; nếu retry, có thể chứa **nhiều giá trị**.
- **$upstream_status**: mã phản hồi của các upstream attempts tương ứng khi có.
- **$upstream_connect_time**: thời gian kết nối tới upstream; không phải biến đo **thời gian tra cứu DNS**.
- **$upstream_response_time** và **$request_time**: giúp phân biệt backend chậm với tổng thời gian ở Nginx.
- **error_log**: thường là nơi có thông báo **no resolver defined**, **could not be resolved**, **connect() failed** và thông tin DNS cụ thể.

**Không có biến Nginx HTTP tiêu chuẩn tên $dns_lookup_time dùng chung cho mọi trường hợp.** Muốn đo sâu thời gian truy vấn DNS có thể cần công cụ DNS/observability riêng, query logs của resolver hoặc tracing phù hợp. Không tự suy “DNS nhanh/chậm” chỉ từ $upstream_connect_time.

### 12.1. Khi retry xảy ra

Ví dụ một request:

~~~text
upstream_addr="10.20.0.11:8080, 10.20.0.22:8080"
upstream_status="502, 200"
status=200
~~~

Điều này có thể cho thấy Nginx thử một IP lỗi rồi chuyển sang peer khác thành công. **Status cuối 200 không chứng minh cả hai IP cùng khỏe**, và một attempt lỗi không đồng nghĩa DNS lookup thất bại. Cần phân tích peer nào đã được dùng, lỗi giai đoạn nào, tính idempotent của request và chính sách proxy_next_upstream.

### 12.2. Nhiều replica Nginx có thể thấy DNS khác nhau

Nếu có ba Nginx pods:

~~~text
proxy-A -> upstream_addr=10.20.0.11:8080
proxy-B -> upstream_addr=10.20.0.22:8080
proxy-C -> upstream_addr=10.20.0.11:8080
~~~

Có thể A/C đang chạy cấu hình static cũ, hoặc resolver cache chưa hết hiệu lực, hoặc các pod đang dùng DNS khác nhau. Kiểm tra **mỗi replica**, thời gian rollout, config version, resolver endpoint và network namespace. Một phép dig từ proxy-B không đủ chứng minh proxy-A đã cập nhật.

## 13. Lab kiểm chứng ba lớp lỗi DNS trong môi trường được phép

Lab này không đòi hỏi phá DNS production. Dùng hostname minh họa **api.lab.internal** trên DNS test mà nhóm bạn có quyền quản lý, hoặc tên test khác phù hợp với mạng lab. Các cổng localhost chỉ là ví dụ. Để thử **DNS stale**, bắt buộc phải có **DNS lab kiểm soát được bản ghi A**, không tự thay DNS đang phục vụ người dùng.

### 13.1. Chuẩn bị backend echo cục bộ

Trong một file được include bên trong **http**, khai báo backend echo:

~~~nginx
server {
    listen 127.0.0.1:19097;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=A; uri=$request_uri\n";
    }
}
~~~

Nếu dùng máy khác cho backend B, chuẩn bị một endpoint thứ hai tương tự, khác nhãn **backend=B** và IP trong cùng mạng thử nghiệm. Đảm bảo service có thể được truy cập qua TCP trước khi thử thay DNS.

### 13.2. Thử lỗi thiếu resolver runtime

Trong một server lab riêng:

~~~nginx
server {
    listen 127.0.0.1:18097;
    server_name _;

    location /api/ {
        set $lab_host api.lab.internal;
        proxy_pass http://$lab_host:19097$request_uri;
    }
}
~~~

**Chỉ kiểm tra trường hợp no resolver defined khi ngữ cảnh http/server/location của lab chưa có resolver kế thừa phù hợp**; nếu file chính đã có resolver, ví dụ này có thể dùng resolver đó và không sinh đúng lỗi dự kiến.

~~~bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:18097/api/hello
~~~

Nếu Nginx cần resolve api.lab.internal qua biến mà chưa có resolver, request thường trả 502 và error log ghi **no resolver defined to resolve api.lab.internal**. Đây là lỗi do **thiếu cấu hình DNS runtime**, không chứng minh record có tồn tại hay không.

### 13.3. Thêm resolver, quan sát NXDOMAIN hoặc kết quả thành công

Thêm trong **server** hoặc **http**:

~~~nginx
# Thay bằng DNS lab thực tế mà Nginx truy cập được.
resolver 10.0.0.53 valid=10s ipv6=off;
resolver_timeout 3s;
~~~

Nếu api.lab.internal chưa có bản ghi A, request có thể trả 502 và error log chuyển sang **could not be resolved (3: Host not found)**. Nếu DNS test có A record trỏ tới backend reachable trên đúng port, request có thể trả body **backend=A**.

Khi chỉnh DNS trong lab, luôn xác nhận bằng **dig @<DNS_LAB_IP> api.lab.internal A** hoặc lệnh tương đương và đối chiếu error log; không dựa vào việc tự thay /etc/hosts để “sửa” resolver runtime.

### 13.4. Đổi IP và so sánh cơ chế static với runtime

Để thấy stale DNS:

1. Chuẩn bị hai backend **A** và **B** có IP/port khác nhau nhưng cùng route, cùng hostname service ở tầng ứng dụng.
2. Tạo DNS A record **api.lab.internal → IP_A**, TTL thấp trong DNS lab.
3. Nạp một Nginx test **upstream tên tĩnh** và một Nginx test khác dùng **resolver runtime/biến**; tách port listener.
4. Xác nhận ban đầu cả hai gọi backend A.
5. Đổi DNS test thành **IP_B** rồi xác nhận authoritative resolver trả IP_B.
6. Khi TTL/valid runtime đã qua, gọi lại và quan sát **$upstream_addr**. Bản dùng runtime có thể chuyển sang IP_B, còn bản tĩnh có thể vẫn gọi IP_A.
7. Kiểm tra cấu hình tĩnh bằng nginx -t rồi reload **chỉ instance lab**; xác nhận IP mới được dùng sau khi cấu hình hợp lệ được áp dụng.

Nếu hai backend A/B dùng địa chỉ khác nhau, nên để cả hai tồn tại song song trong lúc thử. Như vậy quan sát “trỏ vào backend cũ” không gây gián đoạn; sau khi học xong, khôi phục DNS/cấu hình lab theo kế hoạch.

**Giới hạn:** kết quả còn phụ thuộc DNS recursive cache, Nginx version, number of workers, keepalive và cách upstream peer được chọn. TTL là một tham số cache chứ không phải bảo đảm việc mọi kết nối đang mở sẽ được chuyển sang backend mới ngay lập tức.

## 14. DNS upstream trong Docker và Kubernetes: các bẫy vận hành

### 14.1. Docker embedded DNS

Trong một Docker network được quản lý thích hợp, các container có thể gọi nhau bằng service/container name nhờ embedded DNS. Dòng thường thấy trong /etc/resolv.conf của container là:

~~~text
nameserver 127.0.0.11
~~~

Trong hoàn cảnh này, một cấu hình Nginx runtime có thể sử dụng DNS ở **127.0.0.11** nếu DNS đó hoạt động bên trong network namespace của Nginx. Không áp dụng nó cho Nginx chạy trực tiếp trên host hoặc trong Kubernetes mà chưa xác minh.

Nếu backend container bị recreate và IP thay đổi:

- Nginx upstream tên tĩnh có thể giữ IP container cũ đến lần reload.
- Runtime resolver có thể thấy IP mới sau thời gian cache.
- Để giảm rủi ro, có thể dùng DNS/runtime discovery hoặc cấu hình deployment có reload/draining và backend readiness.

### 14.2. Kubernetes Service và headless Service

**Service ClusterIP** thường đem lại một địa chỉ ổn định cho dịch vụ, còn các pod IP có thể thay khi rollout. Nginx kết nối ClusterIP không nhất thiết cần nhận từng IP pod từ DNS. Vấn đề route tới pod sẵn sàng chủ yếu nằm ở Service/endpoints và data plane.

**Headless Service** có thể trả nhiều IP của pod trực tiếp. Khi đó, IP trả về có thể thay nhanh, và Nginx cần mô hình cập nhật peer phù hợp nếu đang dùng các địa chỉ đó làm upstream.

Cần xem cả **readiness** và **termination/draining**: một pod có DNS record còn xuất hiện nhưng chưa thực sự sẵn sàng, hoặc pod đang bị hủy vẫn có kết nối đang mở. Đây không chỉ là vấn đề TTL.

### 14.3. Search domain và tên ngắn

Một tên ngắn như **api-svc** có thể phân giải trong namespace này nhưng không hoạt động ở namespace khác vì **search domains** và DNS policy khác nhau. Tên đầy đủ kiểu **api-svc.app-space.svc.cluster.local** thường giúp kiểm tra minh bạch hơn, nhưng domain suffix cụ thể phải theo cluster thật.

Phân giải tên đầy đủ **không loại bỏ nhu cầu cấu hình resolver Nginx** khi dùng hostname qua biến; nó chỉ làm rõ tên DNS phải hỏi.

## 15. Bảo mật: resolver cũng là một ranh giới tin cậy

DNS ảnh hưởng nơi Nginx gửi request, nên sai cấu hình có thể biến thành rủi ro truy cập:

1. **Không nhận hostname/URL upstream tùy ý từ client** rồi đưa thẳng vào proxy_pass có biến. Điều đó có thể dẫn đến SSRF hoặc open proxy tới metadata service và mạng riêng.
2. **Chỉ dùng DNS resolver đáng tin cậy**, có đường mạng phù hợp; DNS nội bộ không nên để bị giả mạo hoặc thay đổi không kiểm soát.
3. **Giới hạn outbound network** từ Nginx: dù DNS trả một IP không mong muốn, firewall/NetworkPolicy nên cản kết nối tới các đích không thuộc hệ thống.
4. **Phân biệt DNS name với TLS identity.** Nếu chặng Nginx → backend dùng HTTPS, phải thiết lập chính sách xác minh chứng chỉ, hostname/SNI đúng; DNS trả IP không chứng minh đầu kia có danh tính đáng tin.
5. **Giữ danh sách upstream hợp lệ** và quyền sửa DNS record/config theo nguyên tắc ít quyền nhất.
6. **Không log token, Cookie hoặc dữ liệu cá nhân** vào access log để điều tra DNS. Tập trung vào IP upstream, status, request ID và thời gian.

### 15.1. TLS tới upstream cần được xác minh riêng

Ví dụ bổ sung cho một backend HTTPS do tổ chức quản lý:

~~~nginx
location /api/ {
    proxy_pass https://secure-api.service.internal:8443;
    proxy_ssl_server_name on;
    proxy_ssl_name secure-api.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
}
~~~

Đây chỉ là trích đoạn; cần có CA phù hợp, độ sâu xác minh và ứng dụng/backend được cấu hình chính xác. **proxy_ssl_verify** phải được bật có chủ đích cho hệ thống yêu cầu xác thực upstream TLS; không bỏ qua xác minh chỉ để “chữa” hostname error. Nếu IP được phân giải sai nhưng backend ở IP đó có chứng chỉ khác, TLS verification có thể giúp nhận ra sai đích.

## 16. Những hiểu nhầm thường gặp

### 16.1. “DNS TTL 10 giây thì Nginx chắc chắn đổi IP sau 10 giây”

**Sai với upstream tên tĩnh không dùng runtime re-resolution.** TTL không tự kích hoạt lookup lại trong mô hình đó. Với resolver runtime, còn phải xét valid, cache trung gian và các kết nối đã tồn tại.

### 16.2. “Đã có resolver trong nginx.conf thì mọi proxy_pass đều cập nhật DNS”

**Sai.** Cần biết proxy_pass dùng tên tĩnh hay biến, upstream có resolve hay không, và bản Nginx có hỗ trợ hay không.

### 16.3. “getent thành công nghĩa là Nginx resolver runtime thành công”

**Không chắc.** getent có thể dùng /etc/hosts/NSS, trong khi Nginx resolver runtime hỏi DNS server được khai báo riêng. Kết quả chỉ so sánh được khi biết rõ đường phân giải của mỗi bên.

### 16.4. “502 nghĩa là lỗi DNS”

**Sai.** 502 cũng có thể do connection refused, backend trả HTTP không hợp lệ hoặc lỗi upstream khác. Phải xem error log và upstream_addr.

### 16.5. “Thêm proxy_read_timeout sẽ sửa resolver timeout”

**Sai.** DNS runtime dùng cơ chế resolver và resolver_timeout riêng. proxy_read_timeout xử lý thời gian chờ đọc dữ liệu từ upstream.

### 16.6. “Đổi DNS rồi thì kết nối WebSocket đang mở tự chuyển peer”

**Sai.** Một TCP/WebSocket/gRPC stream đang mở không thể tự đổi IP/peer giữa chừng chỉ nhờ DNS. Cần thiết kế reconnect/draining.

### 16.7. “Tắt xác minh TLS hoặc nới firewall để DNS chạy được”

**Không an toàn.** DNS lookup, khả năng kết nối TCP và xác minh TLS là ba bước khác nhau. Chỉ sửa điều kiện gây lỗi thật và vẫn giữ ranh giới bảo mật.

### 16.8. “Chọn valid rất nhỏ luôn tốt”

**Sai.** TTL/valid quá ngắn có thể tăng tải DNS và làm request nhạy hơn với lỗi resolver. Chọn mức phù hợp tốc độ thay đổi backend, khả năng chịu tải DNS và chiến lược rollout.

## 17. Checklist vận hành khi upstream DNS có sự cố

1. Ghi rõ **thời điểm lỗi, hostname, URI, upstream và bản cấu hình** của instance ảnh hưởng.
2. Phân biệt Nginx **không khởi động/reload được** với request đang chạy trả **502/504**.
3. Đọc **error log** nguyên dòng để phân loại **host not found**, **no resolver defined**, **could not be resolved**, **connect() failed** hoặc **timeout**.
4. Kiểm tra **server_name/location/proxy_pass** thật sự được request chọn, tránh debug sai upstream.
5. Xác định đường phân giải: **tĩnh khi load**, **biến runtime**, hay **upstream resolve được hỗ trợ**.
6. Truy vấn hostname A/AAAA qua **DNS mà Nginx dùng**, từ đúng container/pod/host.
7. So sánh **getent** với **dig @DNS** để phát hiện khác biệt NSS, /etc/hosts hoặc DNS server.
8. Nếu record trả nhiều IP, xác minh **từng IP và port** đều truy cập được; xét IPv6.
9. Kiểm tra **TTL/valid, cache DNS trung gian, reload thành công và upstream keepalive** khi nghi IP stale.
10. Với Kubernetes, xác minh **Service/EndpointSlice, pod readiness, headless/ClusterIP** theo topology thực tế.
11. Xác minh TCP rồi TLS rồi HTTP response; không dùng 502 như bằng chứng DNS.
12. Kiểm tra **$upstream_addr**, **$upstream_status**, error log và request ID để biết Nginx thực gọi peer nào.
13. Khi sửa config, chạy **nginx -t** trước và reload có kiểm soát; theo dõi instance nào đã áp dụng.
14. Thử với DNS/backends giả lập trong staging trước khi thay đổi record hoặc resolver ảnh hưởng production.
15. Theo dõi sau sửa: tỷ lệ 502/504, resolver failures, độ trễ, peer distribution, rollout và long-lived connections.

**Không nên chữa triệu chứng bằng cách reload liên tục hàng loạt Nginx instances** khi chưa biết DNS đang sẵn sàng: cấu hình tĩnh có thể tiếp tục không nạp được và làm thay đổi hành vi hệ thống không cần thiết.

## 18. Bài tập vận dụng

### Tình huống A — host not found trong nginx -t

Nginx khai báo:

~~~nginx
upstream api_pool {
    server api.internal.example.test:8080;
}
~~~

Chạy nginx -t thất bại với **host not found in upstream**. Hãy xác định:

- Lỗi xảy ra ở thời điểm nạp cấu hình hay xử lý request?
- Có thể chỉ thêm resolver là đủ không, nếu upstream vẫn là tên tĩnh?
- Cần kiểm tra DNS trong môi trường nào?
- Khi reload bị từ chối, instance Nginx đang chạy có nhất thiết dừng phục vụ không?

### Tình huống B — no resolver defined lúc chạy

Trong location, Nginx dùng:

~~~nginx
set $backend api.internal.example.test;
proxy_pass http://$backend:8080$request_uri;
~~~

Request trả 502 và error log báo **no resolver defined**. Viết cấu hình resolver tối thiểu với DNS server test được cung cấp; giải thích tại sao thêm record vào /etc/hosts không nhất thiết giải quyết runtime DNS.

### Tình huống C — DNS đã đổi nhưng upstream_addr cũ

Tại 10:00, backend ở IP_A; lúc 10:05 DNS đổi sang IP_B, dig của admin đã thấy B. Nginx vẫn ghi upstream_addr=IP_A.

**Yêu cầu:** so sánh giả thuyết upstream static, resolver cache valid/TTL, nhiều Nginx replicas và kết nối keepalive; đưa ra kiểm tra phân biệt từng giả thuyết.

### Tình huống D — Có A record nhưng vẫn 502

DNS trả **10.20.0.11**, Nginx log **connect() failed (111: Connection refused)** tới **10.20.0.11:8080**.

**Yêu cầu:** DNS có còn là nguyên nhân chính không? Bạn sẽ kiểm tra listener backend, cổng, readiness và firewall theo thứ tự nào? Vì sao đổi valid=1s không tự sửa connection refused?

### Tình huống E — Chỉ một trong ba IP hỏng

DNS trả ba A records cho cùng hostname. Một backend cũ đã tắt nhưng record của nó chưa bị xóa. Client báo lỗi ngẫu nhiên.

**Yêu cầu:** truy vấn từng record, thử từng IP với công cụ đúng giao thức, xem $upstream_addr và đề xuất quy trình rollout/record update an toàn.

### Tình huống F — Docker và Kubernetes

Nginx chạy trong container. Trên host, **getent** thành công; trong container, **dig** thất bại. Người vận hành muốn copy **resolver 127.0.0.53** từ host vào container.

**Yêu cầu:** giải thích ranh giới network namespace, kiểm tra /etc/resolv.conf bên trong container và phân biệt embedded DNS Docker với DNS cluster Kubernetes.

### Tình huống G — Runtime hostname do client cung cấp

Một nhóm đề xuất:

~~~nginx
# KHÔNG AN TOÀN: client có thể điều khiển đích proxy.
set $destination $arg_target;
proxy_pass http://$destination;
~~~

**Yêu cầu:** phân tích nguy cơ SSRF, DNS rebinding/open proxy và đề xuất map/allowlist các đích do hệ thống quản trị cùng network egress policy.

### Tình huống H — DNS đổi trong phiên WebSocket dài

Backend WebSocket A đang phục vụ hàng nghìn client, DNS chuyển sang backend B. Một số kết nối cũ vẫn ở A trong khi kết nối mới đi B.

**Yêu cầu:** đây có nhất thiết là lỗi DNS cache không? Giải thích vì sao TCP connection không tự đổi peer và đề xuất draining, reconnect, session storage/offset để chuyển đổi an toàn.

### Câu hỏi tự kiểm tra

1. Lỗi **host not found in upstream** khác **no resolver defined to resolve** ở thời điểm nào?
2. Vì sao hostname trong upstream tĩnh không nhất thiết được cập nhật theo TTL?
3. **resolver** và **resolver_timeout** phục vụ nhu cầu nào trong Nginx runtime?
4. **valid=20s** có tác động tới những cơ chế phân giải nào, và không tác động tới cơ chế nào?
5. Trong trường hợp nào **server ... resolve** cần kiểm tra phiên bản/module và shared zone?
6. Sự khác nhau giữa **getent ahosts** và **dig @DNS** là gì?
7. Tại sao DNS hoạt động trên laptop không chứng minh DNS hoạt động trong pod?
8. A/AAAA/CNAME/TTL/SRV khác nhau ở mục đích gì?
9. Nếu DNS trả IP mới nhưng **$upstream_addr** vẫn là IP cũ, cần đưa ra những giả thuyết nào?
10. Nếu **$upstream_addr** là IP mới và **connect() failed**, nên kiểm tra gì tiếp?
11. Vì sao **proxy_read_timeout** không sửa được lỗi resolver timeout?
12. ClusterIP Service khác headless Service về nguy cơ Nginx giữ pod IP cũ như thế nào?
13. Tại sao **$upstream_connect_time** không phải thời gian DNS lookup?
14. Một WebSocket đang mở có tự chuyển IP khi DNS record thay đổi không?
15. Vì sao không được để client tùy ý quyết định hostname của proxy_pass?
16. Cần gì để Nginx xác minh HTTPS upstream ngoài việc phân giải đúng địa chỉ?
17. Vì sao số lần 502 có thể tăng dù dig cho thấy DNS hợp lệ?
18. Những dấu hiệu nào cho thấy Nginx reload chưa áp dụng cấu hình mới?

**Kết luận:** chẩn đoán DNS của upstream bắt đầu từ câu hỏi **“Nginx phân giải tên lúc nạp cấu hình hay khi xử lý request?”**. Từ đó mới phân biệt **host not found**, **no resolver defined**, **DNS trả lỗi/timeout**, và **record đã đổi nhưng peer vẫn cũ**. Hãy kiểm tra trong đúng namespace/container, hỏi đúng DNS server, so sánh log upstream IP với record thực tế, tách DNS khỏi lỗi TCP/TLS/HTTP và dùng cơ chế cập nhật DNS mà phiên bản Nginx hỗ trợ. Mục tiêu không phải tăng số lần reload hay giảm TTL vô điều kiện, mà là duy trì định tuyến đúng và khả dụng khi backend thay đổi.
