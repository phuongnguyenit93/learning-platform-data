# Ranh giới tin cậy khi chọn máy chủ DNS cho Nginx

Khi cấu hình Nginx chuyển tiếp request đến `api.internal.example.test`, một câu hỏi dễ bị bỏ qua là: **ai quyết định hostname này tương ứng với địa chỉ IP nào?** Đáp án không chỉ liên quan đến hiệu năng DNS. Nếu Nginx nhận câu trả lời sai, request có thể đi nhầm backend, lộ dữ liệu cho máy không được phép, bị chuyển vào một vùng mạng nội bộ nhạy cảm, hoặc tạo lỗi 502 khi dịch vụ thật vẫn hoạt động.

Trong chương **DNS của upstream** thuộc module **NETWORK_PROXY_NGINX**, bài học này đặt việc phân giải tên trong bối cảnh Nginx làm web server/reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Các ranh giới tin cậy tương tự cũng ảnh hưởng tới proxy cache, WebSocket, gRPC, logging, giới hạn lưu lượng và chẩn đoán sự cố.

**Mục tiêu học tập:**

- Xác định đường đi từ hostname cấu hình đến IP upstream, và phân biệt **DNS của hệ điều hành** với directive `resolver` của Nginx.
- Giải thích vì sao nguồn DNS là một thành phần **control plane có quyền ảnh hưởng đến đích kết nối**, nhưng không phải bằng chứng xác thực backend.
- Lựa chọn DNS nội bộ, DNS công cộng hoặc bộ phân giải đặc thù hạ tầng theo **ranh giới mạng và quyền quản trị**.
- Nhận diện rủi ro DNS poisoning, DNS rebinding, split-horizon, hostname do client điều khiển, SSRF và lộ thông tin nội bộ.
- Kết hợp DNS với allowlist, chính sách egress và xác minh chứng chỉ TLS upstream.
- Dự đoán hành vi khi IP đổi, TTL hết hạn, DNS không trả lời, và truy vết lỗi bằng log/kiểm thử có kiểm soát.

## 1. Vì sao chọn DNS server là quyết định bảo mật?

### 1.1. Nginx tin địa chỉ mà tên miền được phân giải ra

Xét luồng:

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> R["DNS resolver đã chọn"]
    R -->|"A/AAAA"| N
    N --> B["Backend IP từ DNS"]
    B --> A["Ứng dụng/API"]
~~~

Client kết nối đến virtual host của Nginx. Nginx lại kết nối đến backend theo cấu hình `proxy_pass` hoặc một cơ chế upstream tương ứng. Khi đích là hostname, một thành phần phân giải DNS trả địa chỉ IP để Nginx tạo kết nối.

Giả sử backend hợp lệ là `10.30.0.25`:

~~~text
api.internal.example.test  ->  10.30.0.25  (mong đợi)
api.internal.example.test  ->  10.30.0.99  (trả lời sai)
~~~

Nếu `10.30.0.99` không phải backend được phép mà Nginx vẫn kết nối, chính sách truy cập hoặc dữ liệu request có thể bị ảnh hưởng. Với HTTP upstream không mã hóa, máy ở địa chỉ sai có thể nhận các header/body được Nginx gửi. Với HTTPS upstream có xác minh đúng chứng chỉ, một đầu cuối không có chứng chỉ hợp lệ thường không thể đóng giả backend thành công, nhưng kết nối vẫn bị gián đoạn và có thể bị tấn công từ chối dịch vụ.

### 1.2. Phân biệt ba loại tin cậy

| Lớp | Câu hỏi | Biện pháp chính |
|---|---|---|
| **Tin DNS resolver** | Nginx hỏi máy chủ DNS nào? Ai vận hành máy đó? | Resolver do tổ chức kiểm soát, bảo vệ đường truy vấn, hạn chế mạng |
| **Tin dữ liệu DNS** | Bản ghi trả về có thể bị sửa hay bị điều khiển không? | Kiểm soát zone/delegation, kiểm tra thay đổi, bảo mật resolver và DNS infrastructure |
| **Tin backend** | Máy nhận kết nối có đúng là dịch vụ mong đợi không? | Xác minh TLS/mTLS, hostname certificate, access/egress policy, auth giữa các dịch vụ |

**Một câu trả lời DNS hợp lệ về mặt cú pháp không chứng minh backend đáng tin.** DNS có thể trả đúng loại bản ghi nhưng trỏ đến IP bị xâm nhập, dịch vụ khác hoặc một máy nằm trong vùng không được phép.

Ngược lại, TLS certificate hợp lệ không chứng minh hệ thống DNS và mạng hoàn toàn an toàn; nó bổ sung kiểm tra danh tính đầu cuối theo tên và CA được tin. Cần các lớp phòng thủ phối hợp, không chọn một trong hai.

### 1.3. Mô hình đe dọa có thể khác nhau

Một nhóm rủi ro thực tế:

1. **DNS answer bị thay đổi** bởi resolver hoặc thành phần mạng bị xâm nhập.
2. **Zone nội bộ bị cấu hình nhầm**: bản ghi trỏ sang môi trường staging, IP cũ hoặc IP của tenant khác.
3. **Hostname bị client điều khiển**: ứng dụng làm proxy đến hostname từ header/query mà chưa xác minh, gây SSRF.
4. **DNS rebinding**: hostname được phép ban đầu trỏ IP công khai, lần phân giải sau lại trỏ IP nội bộ.
5. **DNS outage hoặc resolver quá tải**: hostname không phân giải được, trong khi backend thực tế vẫn đang chạy.
6. **Split-horizon DNS**: cùng tên có câu trả lời khác nhau tùy resolver, mạng hoặc cluster.
7. **DNS cache và keepalive chưa đồng bộ**: record đã đổi nhưng Nginx còn kết nối tới IP trước đó.

Tất cả đều cần được xem là một phần của thiết kế reverse proxy, không chỉ là lỗi “hỏi nhầm DNS”.

## 2. Hai đường phân giải tên mà quản trị viên dễ nhầm

Nginx không dùng một cơ chế DNS duy nhất trong mọi cấu hình. Cần phân biệt **phân giải lúc nạp cấu hình** và **phân giải động lúc vận hành**.

### 2.1. Tên backend cố định có thể được phân giải khi nạp cấu hình

Ví dụ:

~~~nginx
upstream app_backend {
    server app.service.example.test:8080;
}

server {
    listen 8080;
    server_name public.example.test;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
~~~

Trong bố cục thông thường, hostname của `server app.service.example.test:8080` được phân giải khi Nginx nạp cấu hình, thông qua cơ chế resolver của hệ điều hành/môi trường phù hợp. Kết quả có thể được dùng cho các kết nối sau đó **mà không tự thay mỗi lần TTL DNS đổi** nếu không có cấu hình cập nhật động.

Hệ quả quan trọng:

- Khi nạp cấu hình, hostname không phân giải được có thể khiến kiểm tra/nạp cấu hình thất bại với thông báo dạng `host not found in upstream`.
- Khi DNS đã đổi IP, backend trong cấu hình tĩnh **không mặc nhiên được làm mới** chỉ vì TTL hết hạn.
- Reload Nginx có thể khiến tên được phân giải lại khi nạp cấu hình, nhưng đây không phải cơ chế service discovery liên tục, và reload có thể thất bại nếu DNS không khả dụng đúng lúc.

Không kết luận mọi `proxy_pass` hostname đều được `resolver 10.0.0.53;` theo dõi động. Hành vi phụ thuộc **vị trí tên**, **cách khai báo** và **phiên bản Nginx**.

### 2.2. `resolver` của Nginx được dùng khi cần phân giải tại runtime

Ví dụ một hostname lấy từ **biến do cấu hình nội bộ xác định**:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name public.example.test;

        location /api/ {
            set $service_host api.service.example.test;
            proxy_set_header Host $service_host;
            proxy_pass http://$service_host:8080;
        }
    }
}
~~~

Khi `proxy_pass` dùng hostname trong biến và cần phân giải DNS, Nginx có thể dùng resolver được cấu hình bằng directive `resolver`. `valid=30s` đặt thời gian Nginx coi kết quả DNS còn hợp lệ trong bộ nhớ cache resolver của nó, thay cho thời gian TTL theo câu trả lời DNS khi áp dụng; `resolver_timeout` giới hạn thời gian đợi xử lý phân giải trong trường hợp tương ứng.

**Giới hạn của ví dụ:**

- `10.20.0.53` chỉ là địa chỉ minh họa của DNS nội bộ do tổ chức quản lý; thay bằng địa chỉ resolver thực sự được tin cậy.
- `ipv6=off` chỉ phù hợp nếu backend **chắc chắn** không dùng IPv6. Tắt AAAA bừa bãi có thể làm hỏng ứng dụng IPv6-only hoặc dual-stack.
- `resolver` cần đặt ở ngữ cảnh Nginx HTTP hợp lệ, ví dụ `http`, `server` hoặc `location`.
- Biến ở đây được đặt tĩnh bởi Nginx. Đừng thay nó bằng hostname do client nhập nếu chưa thiết kế kiểm soát đích nghiêm ngặt.

Một sai lầm phổ biến là thêm `resolver` rồi nghĩ mọi hostname ở `upstream { server hostname; }` lập tức tự theo DNS. Phải xác định cơ chế lựa chọn upstream và hỗ trợ phân giải động của **phiên bản đang chạy**.

### 2.3. Upstream cập nhật bằng `resolve` cần phiên bản và ngữ cảnh phù hợp

Một số bản Nginx hỗ trợ tham số `resolve` cho server bên trong upstream để theo thay đổi IP qua DNS, cùng vùng bộ nhớ chia sẻ và resolver thích hợp. Ví dụ mô tả hình thức dùng được ở các phiên bản hỗ trợ:

~~~nginx
upstream api_dynamic {
    zone api_dynamic 64k;
    resolver 10.20.0.53 valid=30s;

    server api.service.example.test:8080 resolve;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_dynamic;
    }
}
~~~

**Kiểm tra phiên bản trước khi dùng.** Khả năng sử dụng `server ... resolve` trong Nginx mã nguồn mở có thay đổi theo phiên bản; tham số này đã được cung cấp trong các bản mã nguồn mở hiện đại từ nhánh **1.27.3** (trước đó từng là tính năng thương mại). Một bản Nginx cũ hoặc biến thể đóng gói khác có thể từ chối cú pháp hoặc yêu cầu cấu hình khác. Kiểm tra `nginx -V`, tài liệu gắn với đúng version và `nginx -t`.

Khi dùng dynamic upstream, DNS outage có thể khiến các address cập nhật không kịp hoặc hostname không có đích khả dụng, tùy cache/trạng thái trước đó. **Đây không phải cơ chế health check ứng dụng**: DNS trả IP chưa đủ chứng minh process backend đang nhận kết nối hoặc trả 200.

### 2.4. Bảng phân biệt

| Kiểu cấu hình | Nguồn phân giải chủ yếu | Hành vi khi IP đổi | Chú ý |
|---|---|---|---|
| Tên `server hostname:port` trong upstream tĩnh | Phân giải khi nạp cấu hình theo cơ chế hệ điều hành thích hợp | Không tự bảo đảm cập nhật theo TTL | Reload cần thiết trong nhiều cấu hình |
| `proxy_pass` dùng biến hostname cần DNS | `resolver` Nginx tại runtime | Có thể phân giải lại theo cache/`valid` | Không cho biến nhận hostname tùy ý từ client |
| `upstream server ... resolve` trên version hỗ trợ | `resolver` cho upstream động | Có thể cập nhật địa chỉ khi DNS thay đổi | Cần `zone`, version/packaging phù hợp |
| `proxy_pass http://10.30.0.25:8080;` | Không cần DNS cho IP literal | Không thay đổi theo DNS | Rõ đích nhưng cần quản lý thay đổi IP |

Dùng IP literal tránh một phụ thuộc DNS ở request, nhưng **không tự an toàn hơn về quản trị**: IP có thể được tái sử dụng, dịch vụ chuyển host hoặc ACL bị lạc hậu. DNS nội bộ có thể rất phù hợp nếu ranh giới tin cậy được thiết kế đúng.

## 3. Quyết định tin DNS server nào ở từng môi trường

### 3.1. Phân loại theo mức độ quản trị

| Nguồn DNS | Mục đích thường phù hợp | Ranh giới cần kiểm chứng |
|---|---|---|
| DNS nội bộ của tổ chức | Zone nội bộ cho upstream doanh nghiệp | Ai sửa record/zone? Ai truy cập resolver? Có tách production/staging không? |
| DNS của cluster/container platform | Service discovery theo tên service | Tên đầy đủ, namespace, quyền sửa Service/Endpoint/record, network policy |
| DNS do nhà cung cấp cloud vận hành | Tra cứu dịch vụ nội bộ và công khai trong VPC/VNet | Chính sách network/DNS, private zone, DNS forwarding, quyền thay record |
| Recursive DNS công cộng | Tên public cần chính sách phân giải công khai | Có nhìn thấy private zone không? Query có lộ tên nội bộ? Đường mạng và bảo mật |
| Resolver cài trên chính host hoặc sidecar | Forwarder/cache cho môi trường cụ thể | Nó forward đến đâu, có ghi log và kiểm soát truy cập thế nào? |

**Không chọn DNS server chỉ vì nó phản hồi nhanh.** Một DNS công cộng có thể không có quyền trả lời tên nội bộ; nó cũng làm lộ một phần truy vấn nếu bạn gửi tên service private ra ngoài. Ngược lại, một resolver nội bộ sai cấu hình có thể trả địa chỉ không phù hợp môi trường.

### 3.2. Split-horizon DNS: cùng hostname, nhiều câu trả lời

Ví dụ:

~~~text
Resolver nội bộ 10.20.0.53:
    api.service.example.test -> 10.30.0.25

Resolver ngoài mạng:
    api.service.example.test -> NXDOMAIN hoặc một IP public
~~~

Nếu Nginx container dùng DNS khác host, một câu lệnh `dig` chạy ở máy host có thể thành công trong khi Nginx lỗi. Với Kubernetes hoặc container platform, còn có search domain, namespace và cấu hình DNS riêng của pod/container.

Cần kiểm tra:

- **Process Nginx thực sự chạy trong môi trường mạng nào?**
- **Tên đầy đủ (FQDN) của backend là gì?**
- **Resolver mà Nginx sử dụng trong đúng chế độ phân giải là server nào?**
- **Mạng từ Nginx tới resolver có truy cập UDP/TCP port 53 theo yêu cầu không?**
- **DNS private zone có được gắn vào đúng mạng/cluster không?**

Không lấy “máy quản trị của tôi tra cứu đúng” làm bằng chứng Nginx production cũng đang tra cứu đúng.

### 3.3. Trust không chỉ là địa chỉ IP của DNS server

Ngay cả khi chọn đúng `10.20.0.53`, cần tin cậy đường đi và cách vận hành:

1. Resolver chỉ nhận query từ nguồn phù hợp và được cập nhật vá lỗi.
2. Chính sách firewall/route tránh việc request DNS bị đưa đến dịch vụ giả mạo.
3. Zone và quyền cập nhật record phải được phân tách theo môi trường.
4. Có monitoring lỗi DNS, độ trễ, thay đổi record bất thường.
5. Resolver có cơ chế forward đến upstream DNS phù hợp, không làm rò rỉ zone nội bộ.
6. Hệ thống có phương án khi resolver không hoạt động, không mở fallback sang DNS không được kiểm soát.

Một địa chỉ `resolver` không tự cung cấp mã hóa, xác thực hoặc DNSSEC validation từ đầu đến cuối. Khi cần bảo đảm cao, dùng resolver/forwarder được quản trị với xác thực và bảo vệ hạ tầng phù hợp, không suy rằng directive `resolver` là đủ.

## 4. Các lớp phòng thủ để DNS sai không thành lộ dữ liệu

### 4.1. Tách lựa chọn hostname khỏi dữ liệu client

Đây là cấu hình nguy hiểm về ý tưởng:

~~~nginx
# KHÔNG dùng như một open proxy:
location /fetch/ {
    resolver 10.20.0.53;
    proxy_pass http://$arg_target;
}
~~~

Nếu `$arg_target` do client truyền, client có thể yêu cầu Nginx kết nối tới hostname/IP tùy ý, kể cả địa chỉ nội bộ, loopback hoặc dịch vụ metadata. Đây là dạng **Server-Side Request Forgery (SSRF)**, không phải chức năng service discovery.

Các nguồn có thể bị điều khiển gồm:

- `$host` và `$http_host` do client gửi.
- `$arg_target`/`$arg_url` trong query string.
- Header tùy ý như `$http_x_backend`.
- Một đường dẫn hoặc capture regex được nối vào hostname mà chưa có allowlist.

**Đừng dùng `proxy_pass http://$host;` để định tuyến upstream theo Host của người dùng** trừ khi đó là một hệ thống multi-tenant đã được thiết kế và bảo vệ riêng với chính sách xác minh đích nhiều lớp.

### 4.2. Dùng allowlist do cấu hình kiểm soát

Nếu chỉ có hai dịch vụ được phép, ánh xạ route sang hostname cố định trong cấu hình:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;
    resolver_timeout 5s;

    # map hoạt động trên URI do Nginx xử lý; KẾT QUẢ chỉ gồm
    # hai hostname cố định do người quản trị đưa vào.
    map $uri $selected_backend {
        default               api.service.example.test;
        ~^/api/search/         search.service.example.test;
    }

    server {
        listen 8080;
        server_name public.example.test;

        location ^~ /api/ {
            proxy_set_header Host $selected_backend;
            proxy_pass http://$selected_backend:8080;
        }
    }
}
~~~

Trong ví dụ này, client có thể chọn **route** qua URI nhưng không thể chỉ định một hostname bất kỳ. Tuy nhiên, **allowlist hostname chưa phải kiểm tra IP đích**: một bản ghi của hostname được phép vẫn có thể bị đổi sang một địa chỉ không cho phép.

Để tăng an toàn, kết hợp:

- Quyền thay đổi record hostname đã được cho phép.
- Mạng egress chỉ cho kết nối đến dải backend hợp lệ.
- Hạn chế kết nối tới loopback, link-local và vùng metadata nội bộ không được phép.
- TLS/mTLS và xác minh danh tính backend cho các request nhạy cảm.
- Kiểm tra CNAME và thay đổi DNS record qua audit/alert.

Trong trường hợp user thật sự cần chức năng truy xuất URL bất kỳ, phải thiết kế một dịch vụ fetch riêng có **kiểm tra scheme, domain, địa chỉ IP sau phân giải và sau redirect, chính sách egress và quota**, thay vì biến Nginx public thành một proxy tự do bằng một dòng biến.

### 4.3. DNS rebinding và bản ghi A/AAAA

DNS rebinding là tình huống tên miền đổi câu trả lời IP theo thời điểm hoặc người truy vấn. Một hostname có thể ban đầu phân giải sang IP bên ngoài, sau đó thành `127.0.0.1`, một IP RFC1918 hoặc link-local.

~~~text
Lần 1: allowed-name.example.test -> 203.0.113.20
Lần 2: allowed-name.example.test -> 127.0.0.1
~~~

Nếu ứng dụng chỉ kiểm tra hostname một lần rồi tự tin mọi kết nối sau đều an toàn, có thể gặp SSRF hoặc truy cập sai vùng mạng. Việc dùng `valid=30s` chỉ quyết định thời gian cache DNS của Nginx; **không phải cơ chế chống rebinding**.

Ngoài địa chỉ IPv4 A, cần kiểm tra cả IPv6 AAAA. Một hostname “an toàn ở IPv4” không có nghĩa AAAA không trỏ sang vùng mạng khác. Khi triển khai dual-stack, network policy phải bao phủ cả hai họ địa chỉ.

### 4.4. Không giao quyền cho một DNS resolver không đáng tin vì tiện

Ví dụ một nhóm backend nội bộ vốn phân giải qua resolver của tổ chức nhưng Nginx được trỏ sang resolver tùy ý ngoài mạng để “khỏi lỗi DNS”:

~~~nginx
# Không phù hợp nếu upstream là tên trong private zone:
resolver 8.8.8.8;
~~~

Đây không phải kết luận rằng một dịch vụ DNS công cộng luôn xấu. Vấn đề là **quyền hạn của resolver với domain, dữ liệu truy vấn và bảo mật môi trường**. Một resolver công cộng có thể hợp lý cho một công việc phân giải public, nhưng không nên dùng để giải quyết thiếu cấu hình private zone, và không thay thế một kế hoạch HA DNS nội bộ.

## 5. TLS xác thực upstream ngay cả khi DNS bị ảnh hưởng

### 5.1. HTTPS đến backend cần xác minh danh tính

Nginx có thể nhận HTTPS từ client nhưng chỉ dùng HTTP đến backend. Điều đó có thể chấp nhận trong một số mạng tin cậy đã đánh giá, nhưng nếu DNS trỏ sai địa chỉ hoặc mạng bị xâm nhập, request nội bộ có thể bị lộ.

Khi backend hỗ trợ HTTPS, một ví dụ an toàn hơn:

~~~nginx
server {
    listen 8443 ssl;
    server_name public.example.test;

    ssl_certificate     /etc/nginx/tls/public.crt;
    ssl_certificate_key /etc/nginx/tls/public.key;

    location /api/ {
        proxy_ssl_server_name on;
        proxy_ssl_name api.service.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
        proxy_ssl_verify_depth 2;

        proxy_set_header Host api.service.example.test;
        proxy_pass https://api.service.example.test;
    }
}
~~~

**Giả định:** tệp CA đã tin cậy đúng backend, chứng chỉ backend có SAN cho `api.service.example.test`, Nginx có quyền đọc CA và backend lắng nghe HTTPS đúng port 443. Nếu upstream dùng cổng khác, phải khai báo port thích hợp. Đây là đoạn `server` minh họa, cần đặt trong `http` hiện hữu.

Ý nghĩa:

- `proxy_ssl_server_name on;` bật SNI khi tạo kết nối TLS upstream.
- `proxy_ssl_name` xác định hostname TLS kỳ vọng, giúp không vô tình dùng một tên không khớp chứng chỉ.
- `proxy_ssl_verify on;` yêu cầu Nginx xác minh chứng chỉ upstream.
- `proxy_ssl_trusted_certificate` chỉ định CA tin cậy để xác thực backend.
- `proxy_set_header Host ...` đặt **HTTP Host** gửi backend; Host không phải thay thế cho kiểm tra TLS.

**Cẩn thận:** xác minh chứng chỉ TLS upstream không mặc định bật trong mọi cấu hình Nginx. Nếu muốn dùng HTTPS upstream như một biện pháp xác thực danh tính, phải kiểm tra `proxy_ssl_verify` có đang được bật và CA có đúng không.

### 5.2. Khi DNS bị thay sang IP sai

Ví dụ DNS trả `10.30.0.99` thay cho `10.30.0.25`:

- Nếu địa chỉ sai không có dịch vụ: Nginx có thể gặp connection refused/timeout.
- Nếu có HTTP service không tin cậy và cấu hình `http://`: request có thể tới nhầm máy.
- Nếu có HTTPS service nhưng **không có chứng chỉ hợp lệ cho tên được xác minh**: kết nối TLS upstream phải thất bại thay vì chuyển dữ liệu ứng dụng.
- Nếu máy đích có thể xuất trình chứng chỉ hợp lệ do CA tin cậy cấp cho chính tên đó: TLS verification không tự phát hiện việc DNS chọn “đúng hostname nhưng sai môi trường”. Cần thêm quyền quản trị CA, mTLS/identity, egress policy và phân quyền dịch vụ.

Vì vậy, **DNS trust + network policy + upstream TLS identity** là mô hình nhiều lớp, không phải các biện pháp thay thế lẫn nhau.

### 5.3. HTTP request Host và TLS SNI là hai thứ khác nhau

Trong reverse proxy có thể tồn tại ba tên khác nhau:

1. `server_name` public để chọn virtual host Nginx.
2. Host header mà Nginx gửi tới upstream bằng `proxy_set_header Host ...`.
3. Tên xác minh TLS/SNI upstream qua `proxy_ssl_name`.

Không tùy tiện dùng `$host` của client cho cả ba. Với hệ thống nhiều tenant, chính sách ánh xạ tenant → backend phải có allowlist và điều kiện xác minh riêng. Client không được tự chọn certificate hostname hoặc route nội bộ tùy ý qua Host header.

## 6. DNS cache, TTL và thay đổi địa chỉ backend

### 6.1. TTL không đồng nghĩa backend lập tức đổi sang IP mới

Giả sử service discovery cập nhật:

~~~text
12:00:00  api.service.example.test -> 10.30.0.25  TTL 30s
12:00:15  Record đổi thành          -> 10.30.0.26
12:00:30  DNS cache có thể cần làm mới
~~~

Đây là ví dụ đơn giản về ý nghĩa TTL, **không phải cam kết chuyển IP chính xác tại 12:00:30**. Độ trễ thay đổi còn phụ thuộc:

- Nginx có dùng phân giải động hay chỉ nạp tên khi start/reload?
- Resolver nào trả dữ liệu, có cache ở DNS forwarder/recursive không?
- `valid=...` có thay TTL ở Nginx không?
- Các kết nối HTTP keepalive/TLS upstream đang mở có được tái sử dụng không?
- Bản ghi A/AAAA có nhiều địa chỉ hoặc upstream có nhiều thành viên không?
- Trạng thái retry và passive failure detection có khiến IP cũ tiếp tục được sử dụng không?

Do vậy, kế hoạch đổi IP cần khoảng thời gian chạy song song giữa địa chỉ cũ và mới, drain kết nối, giám sát lỗi và điều kiện rollback. Không xóa backend cũ ngay chỉ vì record DNS đã được sửa.

### 6.2. Chọn `valid` hợp lý

~~~nginx
resolver 10.20.0.53 valid=30s;
resolver_timeout 5s;
~~~

Đây là một ví dụ cân bằng giữa truy vấn lặp lại và độ trễ cập nhật. Không có `valid` chung đúng cho mọi hệ thống:

| Chính sách | Ưu điểm | Rủi ro |
|---|---|---|
| Cache ngắn | Nhận thay đổi IP nhanh hơn | DNS nhiều truy vấn hơn, phụ thuộc resolver cao hơn |
| Cache dài | Giảm tần suất query | Có thể duy trì địa chỉ lỗi/cũ lâu hơn |
| Cache theo TTL từ DNS | Tôn trọng chủ sở hữu zone | TTL có thể không phù hợp mục tiêu failover |
| Tên tĩnh phân giải lúc nạp cấu hình | Đơn giản, dễ kiểm soát | Không cập nhật tự động khi DNS đổi |

Không giảm TTL cực thấp để “bù” việc DNS upstream chưa đáng tin: càng hỏi thường xuyên thì kết quả sai có thể ảnh hưởng thường xuyên hơn. Giải pháp là sửa trust boundary và quy trình quản trị DNS, sau đó chọn TTL theo yêu cầu vận hành.

### 6.3. Dịch vụ chưa sẵn sàng dù DNS trả IP

Phân giải tên thành công chỉ chứng minh resolver trả một địa chỉ. Backend có thể:

- Chưa mở port hoặc từ chối kết nối.
- Đang deploy/restart, trả 503.
- Đã nhận TCP nhưng timeout khi đọc response.
- Trả chứng chỉ TLS không khớp hostname.
- Trả 200 ở health endpoint nhưng API thực bị lỗi.

Cần kết hợp DNS với các tín hiệu kết nối, HTTP/gRPC health và metrics ứng dụng. Chọn DNS server “đang sống” không bảo đảm upstream “đang khỏe”.

## 7. DNS outage và lỗi mà client có thể nhìn thấy

### 7.1. Các tình huống cần phân biệt

| Tình huống | Dấu hiệu khả dĩ | Hướng điều tra |
|---|---|---|
| Hostname tĩnh không phân giải lúc nạp config | `nginx -t` hoặc reload lỗi, ví dụ `host not found in upstream` | Resolver hệ điều hành, private DNS zone, tên/namespace |
| Hostname runtime không có resolver | `no resolver defined to resolve ...` khi xử lý request | Có `resolver` đúng ngữ cảnh runtime không? |
| Resolver runtime timeout | Chờ DNS, request có thể thất bại (thường 502) | `resolver_timeout`, reachability UDP/TCP 53, resolver logs |
| DNS trả NXDOMAIN | Không có địa chỉ cho hostname | Tên đúng không? Private zone có được gắn vào môi trường không? |
| DNS trả địa chỉ cũ | Nginx kết nối nơi không còn backend | Cache/TTL, static vs dynamic, keepalive, thay đổi record |
| DNS trả IP thuộc vùng không cho phép | Egress policy có thể chặn hoặc gây lộ nếu không bảo vệ | Audit record, firewall, TLS identity, SSRF threat model |
| DNS trả nhiều A/AAAA | Nginx có thể chọn/thử các IP khác nhau tùy cấu hình | Theo dõi `$upstream_addr` và từng lần thử |
| HTTPS upstream bắt tay TLS thất bại | Có thể thấy 502 và lỗi certificate verify | CA, SAN/SNI, `proxy_ssl_verify`, DNS target |

**Đừng coi status 502 là bằng chứng DNS chắc chắn lỗi.** Kết nối upstream refused, response header hỏng hoặc TLS lỗi cũng có thể tạo 502. Mặt khác, một DNS resolver bị thao túng có thể dẫn request tới một máy trả 200, khiến chỉ nhìn status càng khó phát hiện.

### 7.2. DNS timeout không phải HTTP upstream timeout

Hai giai đoạn khác nhau:

~~~text
Nginx
  → DNS resolver: tìm IP hostname
  → Kết nối TCP/TLS tới IP đã chọn
  → Gửi HTTP request
  → Chờ response header/body
~~~

`resolver_timeout` liên quan đến chờ phân giải DNS. `proxy_connect_timeout` liên quan thiết lập kết nối tới upstream. `proxy_read_timeout` liên quan chờ giữa các lần đọc từ upstream.

Tăng `proxy_read_timeout` không tự chữa lỗi DNS timeout. Ngược lại, tăng `resolver_timeout` khi record đã trỏ sai backend có thể chỉ khiến user đợi lâu hơn.

### 7.3. Không tạo fallback DNS tùy ý khi resolver nội bộ hỏng

Một lỗi vận hành thường gặp là chuyển ngay mọi request sang resolver công cộng bất kỳ khi private DNS gián đoạn. Điều này có thể tạo:

- NXDOMAIN cho service nội bộ.
- Truy vấn tên ứng dụng private bị tiết lộ.
- Câu trả lời A/AAAA khác với thiết kế.
- Truy cập vào địa chỉ public không đúng trust zone.

Nên có kế hoạch **HA resolver được duyệt** hoặc forwarder dự phòng nằm cùng ranh giới tin cậy. Nginx hỗ trợ khai báo nhiều DNS resolver trong một số cấu hình, nhưng chính sách dùng chúng phải dựa trên khả năng kiểm soát, không dựa vào giả định “bất kỳ DNS nào còn sống đều tốt”.

Ví dụ nếu có **hai resolver nội bộ tương đương về quyền hạn**:

~~~nginx
resolver 10.20.0.53 10.20.0.54 valid=30s;
resolver_timeout 5s;
~~~

Cả hai phải có private zone và chính sách DNS tương đương. Nếu một resolver trả IP khác, vấn đề không được giải quyết bằng cách chỉ thêm IP resolver thứ hai; cần xử lý sự không nhất quán trong control plane.

## 8. Kiểm soát mạng: DNS không thay thế firewall

Giả sử Nginx được phép gọi chỉ hai backend `10.30.0.25:8080` và `10.30.0.26:8080`. Nếu một record sai trỏ sang `169.254.169.254` hoặc `127.0.0.1`, cấu hình Nginx phân giải thành công không có nghĩa **kết nối đó được phép về mặt bảo mật**.

Các biện pháp phòng vệ:

- Chỉ cho Nginx egress tới backend hoặc subnet/port đã được phê duyệt.
- Chặn truy cập tới metadata endpoint, link-local, loopback hoặc vùng quản trị không cần thiết trong bối cảnh proxy có dữ liệu người dùng điều khiển.
- Tách mạng production/staging và tài khoản DNS có quyền sửa record.
- Nếu backend động có IP thay đổi, dùng cơ chế egress policy theo service identity/network policy hoặc dải được quản lý đúng, thay vì mở toàn Internet.
- Giám sát khi đích kết nối trong `$upstream_addr` xuất hiện IP lạ.

IP tĩnh trong allowlist cũng cần quản lý vòng đời vì địa chỉ có thể được cấp lại. Không dựa vào DNS hoặc địa chỉ IP như một dạng xác thực nghiệp vụ cho các request có credential.

## 9. Kiểm toán cách tên upstream được tạo

### 9.1. Những nguồn biến dễ tạo SSRF

Một đoạn cấu hình như:

~~~nginx
location /proxy/ {
    resolver 10.20.0.53;
    proxy_pass http://$http_x_backend;
}
~~~

đặt quyền chọn backend vào một header mà client có thể tự gửi. Nếu Nginx có mạng truy cập sâu vào nội bộ, request từ Internet có thể được chuyển tới nơi không dự kiến.

Tương tự, cấu hình `proxy_pass http://$arg_host;`, `proxy_pass http://$host;`, hoặc ghép một capture regex tùy ý thành hostname đều cần bị xem xét như **điểm vào không tin cậy**.

Với các hệ thống routing động hợp lệ, nên:

1. Giới hạn danh sách hostname/service từ cấu hình hoặc một service registry được xác thực.
2. Kiểm soát record DNS của từng hostname và các CNAME phụ thuộc.
3. Giới hạn IP/port egress phía mạng.
4. Xác minh TLS/mTLS tên backend.
5. Ghi lại route được chọn và upstream IP thực tế để phát hiện bất thường.
6. Không forward credential tùy tiện tới dịch vụ mới chỉ vì DNS trả một IP.

### 9.2. Tên DNS không phải danh sách dịch vụ được phép

`api.service.example.test` và `db.service.example.test` có thể cùng dùng resolver nội bộ, nhưng **không có nghĩa Nginx public được phép gọi cả hai**. DNS trả record cho ứng dụng không phải một quyết định authorization.

Cũng cần nhớ DNS CNAME:

~~~text
api.service.example.test  CNAME  backend-blue.service.example.test
backend-blue.service.example.test  A 10.30.0.25
~~~

Nếu quyền sửa tên `backend-blue` thuộc nhóm khác, kiểm toán chỉ bản ghi CNAME phía trước chưa đủ. Với dịch vụ nhạy cảm, phải biết **ai kiểm soát chuỗi tên cuối cùng** và nơi endpoint thực sự chạy.

## 10. Logging và đo lường khi DNS không như mong đợi

### 10.1. Nginx access log tập trung vào đích kết nối

Một định dạng log có thể khai báo trong `http`:

~~~nginx
log_format upstream_dns_audit
    'rid=$request_id host="$host" uri="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'u_connect="$upstream_connect_time" '
    'u_header="$upstream_header_time" '
    'u_response="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name public.example.test;

    access_log /var/log/nginx/upstream-dns.log upstream_dns_audit;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Trong ví dụ này, backend là IP literal để minh họa **định dạng log**, không phát sinh tra cứu DNS. Khi chuyển đích thành hostname theo cấu hình phù hợp, `$upstream_addr` giúp biết Nginx đã cố kết nối IP/port nào.

Ý nghĩa cần nhớ:

| Biến | Trả lời câu hỏi |
|---|---|
| `$upstream_addr` | Nginx thực sự kết nối hoặc đã thử các địa chỉ upstream nào? |
| `$upstream_status` | Từng lần thử nhận trạng thái gì hoặc bị lỗi? |
| `$status` | Client cuối nhận trạng thái nào? |
| `$upstream_connect_time` | Thiết lập kết nối upstream mất bao lâu? |
| `$upstream_header_time` | Chờ response header từ upstream bao lâu? |
| `$request_time` | Thời gian Nginx xử lý request tổng thể là bao lâu? |
| `$request_id` | Có thể liên hệ log Nginx với backend nào qua correlation ID? |

**Không có một biến access log chuẩn đơn giản luôn cho biết toàn bộ lịch sử truy vấn DNS và TTL của từng request.** Khi lỗi liên quan DNS, cần đối chiếu Nginx error log với log từ resolver/service discovery. `$upstream_addr` phản ánh **đích kết nối**, không chứng minh vì sao resolver chọn địa chỉ đó.

### 10.2. Kết hợp error log và DNS log

Với lỗi như `host not found`, `no resolver defined`, `could not be resolved` hoặc timeout, tìm:

- Nginx có đang dùng kiểu phân giải tĩnh hay động?
- Tên được hỏi có đúng FQDN và namespace không?
- Resolver có nhận query từ đúng nguồn và trả lời gì?
- Tại thời điểm đó record A/AAAA/CNAME có gì?
- Có tường lửa chặn DNS, DNS server quá tải hoặc cache âm (negative caching) không?
- Sau khi phân giải, connection failure hay TLS verification có mới là nguyên nhân thực tế?

Không bật debug logging toàn cục kéo dài trên production chỉ để theo DNS; nó có thể tạo nhiều dữ liệu nhạy cảm/ảnh hưởng hiệu năng. Giới hạn phạm vi và thời gian, dùng quan sát tại resolver trước nếu đủ.

### 10.3. Phân biệt hai đường lỗi quan trọng

~~~text
A. Resolver lỗi:
   Nginx -> DNS không nhận địa chỉ hợp lệ
   Nginx -> chưa kết nối backend theo tên đó

B. Backend lỗi:
   Nginx -> DNS trả 10.30.0.25 thành công
   Nginx -> kết nối 10.30.0.25:8080 bị refused/timeout
~~~

Cả hai có thể đưa client đến một lỗi gateway, nhưng cách khắc phục hoàn toàn khác. Chẩn đoán đúng nguồn giúp tránh tăng `proxy_read_timeout` khi vấn đề là resolver, hoặc thay DNS server khi vấn đề là backend process chưa chạy.

## 11. Quy trình kiểm thử có kiểm soát

### 11.1. Kiểm tra cú pháp và version trước

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V` cho biết phiên bản/build, quan trọng nếu sử dụng `upstream server ... resolve`.
- `nginx -t` kiểm tra cú pháp và một số điều kiện nạp cấu hình. Với hostname tĩnh không phân giải được, lỗi có thể xuất hiện ngay lúc này.
- `nginx -T` in cấu hình đã gộp để tìm directive `resolver` tại đúng ngữ cảnh hoặc hostname dùng trong `proxy_pass`.

Chỉ chia sẻ cấu hình đã được kiểm tra loại bỏ thông tin nhạy cảm. Nếu quản lý bằng systemd, khi thay đổi đã kiểm tra hợp lệ có thể reload bằng `sudo systemctl reload nginx`; container/instance riêng cần lệnh phù hợp.

### 11.2. Hỏi đúng resolver, không chỉ hỏi DNS mặc định của host

Giả sử resolver Nginx được cấu hình là `10.20.0.53`:

~~~bash
dig @10.20.0.53 api.service.example.test A +short
dig @10.20.0.53 api.service.example.test AAAA +short
dig @10.20.0.53 api.service.example.test CNAME +short
~~~

Lệnh `dig` cần có trong môi trường đang thử. So sánh với nguồn DNS được chỉ định của host:

~~~bash
getent ahosts api.service.example.test
~~~

`getent` sử dụng cơ chế NSS/resolver của hệ điều hành. Nó **không chứng minh** directive `resolver` runtime của Nginx dùng cùng nguồn. Nếu Nginx chạy trong container, phải kiểm tra từ đúng môi trường mạng/container, vì host và container có thể có nguồn DNS khác.

Không dùng kết quả DNS công cộng của một laptop ngoài cluster để kết luận private service trong cluster đã cấu hình đúng.

### 11.3. Kiểm tra kết nối, Host và TLS đúng cách

Với backend HTTPS đã có chứng chỉ hợp lệ:

~~~bash
curl -v --connect-timeout 3 \
  https://api.service.example.test/health
~~~

Một phép thử này còn phụ thuộc DNS/CA của **máy chạy curl**. Nếu muốn ép kết nối đến IP cụ thể mà vẫn kiểm tra hostname và SNI của đích, dùng:

~~~bash
curl -v \
  --resolve api.service.example.test:443:10.30.0.25 \
  https://api.service.example.test/health
~~~

`--resolve` thay DNS phía **curl**, không thay câu trả lời mà Nginx dùng cho `proxy_pass`. Nó hữu ích để kiểm chứng TLS/ứng dụng ở một IP cụ thể, nhưng không chứng minh Nginx đã truy vấn resolver nào.

Nếu CA backend nội bộ, dùng `--cacert /path/to/internal-ca.pem` theo chính sách. `-k` chỉ phù hợp tạm khi cô lập lỗi mạng/TLS trong lab; không dùng việc bỏ kiểm tra certificate như cách vận hành thường xuyên.

### 11.4. Dò sự thay đổi DNS và phân giải runtime

Trong môi trường thử nghiệm riêng:

1. Cho service name phân giải đến `10.30.0.25`; kiểm chứng Nginx gọi backend A.
2. Thay record có kiểm soát sang `10.30.0.26`, trong khi cả A và B còn sẵn sàng.
3. So sánh hành vi **cấu hình tĩnh** với **cấu hình có runtime resolver/resolve**.
4. Quan sát `$upstream_addr` theo thời gian, cache TTL và các kết nối keepalive còn dùng A.
5. Tắt A **sau khi** xác nhận traffic đã chuyển sang B, ghi các lỗi còn lại.
6. Hoàn tác record và kiểm tra đường hồi phục.

Không sửa DNS production chỉ để minh họa. Nếu có retry/failover, log có thể chứa nhiều IP upstream, cần kiểm tra request thật cuối cùng đến backend nào.

### 11.5. Kiểm thử an ninh với nguồn hostname không đáng tin

Trong lab, cố tình gửi các request có giá trị như:

~~~http
GET /api/items?target=127.0.0.1 HTTP/1.1
Host: public.example.test
X-Backend: 169.254.169.254
~~~

Kỳ vọng ở **cấu hình an toàn**: các trường do client gửi không làm đổi hostname/IP upstream; Nginx chỉ proxy đến backend đã cho phép. Không yêu cầu máy thật thực hiện truy cập tới endpoint metadata hoặc quét mạng; chỉ kiểm tra mapping và log trong môi trường cô lập.

Nếu endpoint hỗ trợ chọn backend từ một danh sách hợp lệ, thử cả giá trị ngoài allowlist và chứng minh nó bị từ chối **trước bước phân giải/kết nối**. Với một hostname nằm trong allowlist, cũng cần kiểm tra chính sách mạng vẫn chặn IP ngoài phạm vi khi bản ghi bị đổi.

## 12. Case study: DNS trong hệ thống nhiều tầng

### 12.1. Kiến trúc ví dụ

~~~mermaid
flowchart LR
    U["Người dùng Internet"] --> E["Edge Nginx: HTTPS"]
    E -->|"https://api.service.example.test"| A["Origin proxy"]
    A -->|"DNS query private"| D["Resolver nội bộ"]
    D -->|"A 10.30.0.25"| A
    A --> S["API backend 10.30.0.25"]
    S --> DB["Dịch vụ dữ liệu"]
~~~

Ở đây một public Nginx tiếp nhận client; origin proxy nhận request từ edge và phân giải tên service nội bộ bằng private resolver. Những ranh giới quan trọng:

- **Client → edge:** public Host/SNI không được trở thành hostname backend tùy ý.
- **Edge → origin:** cần xác minh upstream identity, không chỉ tin địa chỉ DNS.
- **Origin → DNS:** chỉ resolver nội bộ có quyền trả lời service name.
- **Origin → backend:** mạng egress và TLS/mTLS giới hạn đích và xác thực dịch vụ.
- **Backend → DB:** nguyên tắc quyền tối thiểu; một proxy bị chiếm không được phép gọi DB tùy ý.

Ngay cả khi phần mềm Nginx không có lỗi bảo mật, một DNS record private bị sửa sai vẫn có thể làm origin gọi nhầm một service. Vì vậy, **quyền thay record DNS cũng gần với quyền thay routing ứng dụng** trong mô hình này.

### 12.2. Bài toán: backend đổi IP sau deploy

Một nhóm triển khai rolling update `10.30.0.25` → `10.30.0.26`. Nếu origin Nginx dùng tên tĩnh chỉ được phân giải khi nạp cấu hình, sửa DNS record có thể **không đủ**. Nếu dùng dynamic resolver, cần tính TTL/cache, giữ backend cũ trong giai đoạn chuyển tiếp và quan sát keepalive. Nếu record bị cập nhật trước khi backend mới sẵn sàng, Nginx có thể tạo 502/504.

Phương án tốt không chỉ “đợi TTL” mà có checklist:

1. Backend mới trả health/ready và có chứng chỉ đúng.
2. DNS/service registry cập nhật đúng môi trường.
3. Nginx được cấu hình kiểu resolution phù hợp.
4. Địa chỉ cũ được drain trong khoảng chuyển tiếp.
5. Logs/metrics xác nhận IP mới nhận traffic.
6. Có khả năng rollback, không xóa dịch vụ cũ quá sớm.

### 12.3. Bài toán: staging trỏ vào production

Nếu hostname `api.service.example.test` trong staging bị phân giải về IP production, request test có thể mang token hoặc dữ liệu không mong muốn đến hệ thống thật. Để tránh:

- Dùng private zone và tên service phân biệt môi trường.
- Tách quyền sửa record staging/production.
- Giới hạn network egress của staging tới backend staging.
- Dùng TLS identity/certificates/service accounts riêng.
- Kiểm tra `$upstream_addr` và hostname upstream trong smoke test.

DNS server nội bộ **không đồng nghĩa với an toàn** nếu mọi môi trường chia sẻ cùng quyền sửa zone và cùng mạng không phân tách.

## 13. Những hiểu lầm phổ biến

| Nhận định dễ sai | Cách hiểu đúng |
|---|---|
| “Thêm `resolver` là mọi hostname tự cập nhật theo DNS” | Phải phân biệt resolution tại nạp cấu hình, dùng biến runtime và upstream `resolve` được version hỗ trợ |
| “Chỉ cần DNS trả đúng IP thì backend đáng tin” | DNS không xác thực ứng dụng; cần TLS/mTLS và chính sách mạng |
| “DNS public có thể thay DNS private khi nó lỗi” | Private zone/split-horizon và rò rỉ tên nội bộ khiến phương án này thường sai |
| “`valid=1s` chống DNS rebinding” | TTL/cache không ngăn hostname trả IP ngoài phạm vi |
| “`proxy_pass http://$host;` là routing linh hoạt vô hại” | Host do client ảnh hưởng, có thể tạo open proxy/SSRF |
| “Xác thực HTTPS client là đủ bảo vệ kết nối Nginx→backend” | TLS phía client và TLS upstream là **hai kết nối khác nhau** |
| “Backend luôn khỏe nếu DNS trả một A record” | DNS chỉ trả địa chỉ; health ứng dụng là kiểm tra khác |
| “502 chắc chắn do DNS” | Có thể do kết nối, TLS, header không hợp lệ hoặc backend |
| “Đổi IP DNS xong thì Nginx dùng ngay IP mới” | Phụ thuộc static/dynamic resolution, TTL, cache, keepalive và rolling deployment |
| “Hạn chế hostname trong map là đủ chống SSRF” | Record hostname có thể đổi; cần egress policy, xác thực backend và kiểm soát redirect |
| “Có hai DNS server luôn tăng độ tin cậy” | Chỉ đúng khi cả hai cùng quyền hạn, zone và chính sách nhất quán |
| “`getent` trên host phản ánh đúng Nginx runtime DNS” | Có thể khác vì OS resolver vs Nginx resolver và mạng container |

## 14. Checklist triển khai

Trước khi đưa Nginx proxy upstream theo hostname lên production, trả lời:

1. **Hostname nào được phép?** Client có thể điều khiển hostname/port không?
2. **Kiểu resolution nào đang dùng?** Static lúc start/reload, runtime resolver, hay upstream `resolve`?
3. **Phiên bản Nginx có hỗ trợ cú pháp không?** Đã thử `nginx -V` và `nginx -t` chưa?
4. **DNS server nào chịu trách nhiệm?** Có cùng ranh giới tin cậy với private zone không?
5. **Ai có quyền sửa DNS record/CNAME và resolver config?** Có audit thay đổi không?
6. **Mạng kết nối DNS an toàn không?** Resolver reachable và được quản trị, không dùng nguồn không tin cậy?
7. **Đã kiểm tra A và AAAA chưa?** IPv4/IPv6, port và private/public IP có đúng không?
8. **Có ngăn IP đích ngoài phạm vi không?** Egress policy hoặc mạng phân đoạn?
9. **Có xác thực backend bằng TLS/mTLS không?** `proxy_ssl_verify on`, CA và SNI đúng?
10. **TTL/`valid`/keepalive phù hợp thế nào?** Có kế hoạch chuyển IP và drain không?
11. **Có HA resolver hợp lệ không?** Các resolver dự phòng có chung chính sách private zone?
12. **Logging có phân biệt DNS lỗi với connect/TLS/backend lỗi không?** Đã đối chiếu `$upstream_addr` và error log?
13. **Có kiểm tra DNS rebinding hoặc record bị đổi sang IP sai trong lab không?**
14. **Có chặn truy vấn tùy ý qua client Host/query/header không?**
15. **Đã thử lỗi DNS, backend down và certificate mismatch riêng rẽ chưa?**

## 15. Bài tập thực hành và tự kiểm tra

1. Một upstream `server api.service.example.test:8080;` dùng Nginx cấu hình tĩnh. Nếu record A đổi sau deploy, vì sao Nginx có thể vẫn kết nối IP cũ? Cách kiểm tra và khắc phục ra sao?
2. Phân biệt vai trò của DNS resolver hệ điều hành và directive `resolver` ở Nginx với `proxy_pass` có biến hostname.
3. Cấu hình Nginx dùng `resolver 10.20.0.53 valid=30s;`. Nó có tự chứng thực record DNS hoặc backend không? Nêu các lớp bảo vệ bổ sung.
4. Khi private resolver trả `10.30.0.25` nhưng public DNS trả NXDOMAIN cho cùng hostname, điều này có chắc là DNS hỏng không? Giải thích split-horizon.
5. Một proxy dùng `proxy_pass http://$http_x_backend;`. Chỉ ra nguồn input không tin cậy và những IP/vùng mạng có thể bị truy cập trái phép nếu không có egress policy.
6. Trong map chỉ cho phép hostname `api.service.example.test`, nếu record của hostname đó đổi sang loopback thì hostname allowlist có còn đủ không? Đề xuất kiểm soát khác.
7. Với upstream HTTPS, phân biệt `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify` và `proxy_ssl_trusted_certificate`. Vì sao HTTP Host không thay thế TLS verification?
8. Khi backend TLS trả chứng chỉ không khớp hostname đã xác minh, Nginx nên tiếp tục proxy request hay dừng? Client có thể nhìn thấy lỗi gì?
9. Với resolver timeout nhưng backend khỏe, vì sao tăng `proxy_read_timeout` không giải quyết tận gốc?
10. So sánh cache DNS dài và ngắn về cập nhật IP, tải resolver, độ nhạy với DNS outage và record sai.
11. Viết lệnh `dig` để kiểm tra A và AAAA từ **đúng** resolver `10.20.0.53`, rồi giải thích vì sao `getent` trên host có thể cho kết quả khác.
12. `curl --resolve` có thay resolver mà Nginx sử dụng cho upstream không? Nó hữu ích để kiểm tra phần nào?
13. Khi có hai backend IP cũ/mới, lập kế hoạch rolling deploy không cắt traffic dù DNS TTL chưa hết.
14. Một upstream log có `$status=502` nhưng `$upstream_addr` đã có IP cụ thể. Hãy nêu các nguyên nhân **không phải DNS** có thể dẫn đến 502.
15. Vẽ sơ đồ trust boundary client → edge Nginx → internal origin → private DNS → backend. Ghi chính sách bảo vệ cho mỗi đường.
16. Một DNS server nội bộ bị xâm nhập nhưng backend yêu cầu TLS certificate đúng tên và mTLS. Rủi ro nào đã giảm, rủi ro nào vẫn còn?
17. Khi một hostname có CNAME sang zone do nhóm khác quản lý, vì sao việc chỉ kiểm toán record ở tên đầu chưa đủ?
18. Nêu những số liệu và log giúp phát hiện hệ thống vẫn trả 200 nhưng nhiều request đang kết nối sang một IP backend bất thường.
19. Thiết kế phép thử cho một hostname runtime resolver: lần đầu trỏ backend A, sau đó backend B; ghi timestamp, `$upstream_addr`, TTL/`valid` và các kết nối cũ.
20. Với proxy cho phép truy xuất URL do người dùng cung cấp, hãy giải thích vì sao **chỉ Nginx resolver** không đủ làm biện pháp SSRF protection, và liệt kê các kiểm soát của dịch vụ fetch riêng.

**Kết luận:** chọn DNS server cho Nginx là việc chọn **một nguồn dữ liệu có thể điều khiển nơi reverse proxy gửi request**. DNS cần nằm trong ranh giới quản trị phù hợp, nhưng kết quả của nó vẫn phải được ràng buộc bởi danh sách dịch vụ được phép, chính sách mạng và xác thực backend. Một cấu hình tốt không chỉ phân giải đúng tên mà còn **không cho dữ liệu bên ngoài biến Nginx thành proxy tùy ý**, có kế hoạch khi DNS đổi/hỏng và có log đủ để phát hiện đích upstream bất thường.
