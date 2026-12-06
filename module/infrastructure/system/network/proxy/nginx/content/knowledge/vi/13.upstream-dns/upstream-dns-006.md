# Dùng resolve trong upstream và kiểm tra phiên bản, zone cùng điều kiện hỗ trợ

## 1. Bài toán: backend đổi IP nhưng Nginx vẫn gọi địa chỉ cũ

Trong module **NETWORK_PROXY_NGINX**, Nginx đóng vai trò web server và reverse proxy, kết hợp virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Khi backend được triển khai bằng container, máy ảo hoặc hệ thống điều phối, **tên dịch vụ có thể giữ nguyên nhưng IP thay đổi**. Đây là lý do cần hiểu chính xác cơ chế phân giải DNS của Nginx.

Giả sử một HTTP API được công bố bằng tên DNS nội bộ:

~~~text
api.internal.example:8080

Trước rollout: A api.internal.example = 10.20.1.11
Sau rollout:  A api.internal.example = 10.20.1.27
~~~

Nginx vẫn kết nối được tới **10.20.1.11** khi khởi động, nhưng backend đó bị thay thế sau rollout. Nếu Nginx chỉ lấy kết quả DNS lúc nạp cấu hình và không có cơ chế cập nhật, các request tiếp theo có thể tiếp tục thử IP cũ và sinh **502**, **504** hoặc timeout.

Một cấu hình dễ gặp:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:8080;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

**Tên DNS trong server upstream không tự bảo đảm Nginx sẽ tra cứu DNS lại khi bản ghi đổi.** Muốn chủ động theo dõi thay đổi địa chỉ, cần một tổ hợp cấu hình thích hợp với **resolve**, **resolver** và **zone**, đồng thời kiểm tra bản Nginx thực sự hỗ trợ.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phân giải DNS khi nạp cấu hình** với **phân giải động khi Nginx đang chạy**.
2. Giải thích vai trò riêng của **server ... resolve**, **resolver**, **zone**, **valid** và **resolver_timeout**.
3. Kiểm tra phiên bản Nginx, build/edition và các điều kiện hỗ trợ bằng **nginx -V** và **nginx -t**.
4. Viết một HTTP upstream có thể theo dõi bản ghi **A/AAAA** thay đổi mà không cần reload chỉ để lấy IP mới.
5. Hiểu tương tác với nhiều IP DNS, cân bằng tải, trạng thái upstream, timeout và failover.
6. Kiểm thử trong môi trường lab bằng cách đổi bản ghi DNS và đối chiếu **$upstream_addr**, log, kết quả DNS.
7. Nhận diện giới hạn về DNS TTL, độ trễ cập nhật, bảo mật DNS, container/Kubernetes và TLS upstream.

## 2. Tên DNS, upstream group và địa chỉ kết nối là ba thứ khác nhau

Xét request:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
~~~

Cấu hình:

~~~nginx
upstream orders_pool {
    server api.internal.example:8080;
}

server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://orders_pool;
    }
}
~~~

Ba tên/địa chỉ ở đây có mục đích khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Host mà client truy cập | **shop.example.test** | Nginx dùng cho virtual host, HTTP Host và ứng dụng nếu chuyển tiếp. |
| Tên nhóm upstream | **orders_pool** | Định danh logic trong file cấu hình Nginx. |
| Tên DNS của backend | **api.internal.example** | Được phân giải thành một hoặc nhiều địa chỉ IP. |
| Endpoint cuối cùng | **10.20.1.11:8080** | Địa chỉ và cổng mà Nginx mở kết nối TCP tới. |

Nginx không yêu cầu tên upstream **orders_pool** là bản ghi DNS. Tên đó tồn tại trong cấu hình để được **proxy_pass http://orders_pool;** tham chiếu.

Đổi IP của **api.internal.example** không nhất thiết phải đổi HTTP Host client hoặc URI backend nhận. Đây là các quyết định độc lập: **đích kết nối**, **HTTP headers** và **đường dẫn chuyển tiếp**.

## 3. Hai cơ chế phân giải DNS cần phân biệt

### 3.1. Tên DNS tĩnh trong upstream

~~~nginx
upstream static_pool {
    server api.internal.example:8080;
}
~~~

Với cấu hình hostname upstream tĩnh thông thường, Nginx phân giải tên khi nạp cấu hình. Nếu DNS trả về nhiều địa chỉ IP, Nginx có thể sử dụng chúng làm nhiều địa chỉ backend tương ứng.

Tuy nhiên, khi DNS thay đổi **sau khi cấu hình đã nạp**, chỉ thị **server** như trên không tự yêu cầu cập nhật tập địa chỉ liên tục. Reload thành công có thể làm Nginx phân giải lại tên theo cơ chế nạp cấu hình.

### 3.2. Giám sát DNS động bằng server ... resolve

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream dynamic_pool {
        zone dynamic_pool 128k;
        server api.internal.example:8080 resolve;
    }
}
~~~

Trong cấu hình có hỗ trợ:

- **resolve** báo cho Nginx theo dõi thay đổi địa chỉ IP của tên backend.
- **resolver** chỉ định DNS server mà Nginx dùng cho hoạt động phân giải cần thiết.
- **zone** cung cấp shared memory cho cấu hình và trạng thái runtime của nhóm upstream, là điều kiện bắt buộc của **resolve**.
- Khi kết quả DNS thay đổi, Nginx có thể cập nhật địa chỉ backend trong nhóm **mà không cần restart hoặc reload chỉ để áp dụng IP mới**.

**10.20.0.53** là địa chỉ DNS minh họa. Người học phải thay bằng resolver thực sự truy cập được từ nơi Nginx chạy; các tên **internal.example** cũng chỉ là tên giả định trong lab.

### 3.3. Dòng thời gian của một rollout

~~~mermaid
sequenceDiagram
    participant D as DNS nội bộ
    participant N as Nginx có resolve
    participant A as Backend 10.20.1.11
    participant B as Backend 10.20.1.27
    Note over D,N: Ban đầu DNS A = 10.20.1.11
    N->>D: Phân giải api.internal.example
    D-->>N: 10.20.1.11, TTL
    N->>A: HTTP request
    A-->>N: HTTP response
    Note over D: Rollout đổi A = 10.20.1.27
    Note over N: Cần chờ cơ chế cache/TTL và refresh
    N->>D: Tra cứu lại khi đến thời điểm
    D-->>N: 10.20.1.27, TTL
    N->>B: HTTP request mới
    B-->>N: HTTP response
~~~

Đây là sơ đồ khái niệm, **không có nghĩa Nginx truy vấn DNS cho từng request**, cũng không có nghĩa mỗi request ngay sau khi bản ghi DNS đổi đều chuyển tức thì sang IP mới. Thời điểm cập nhật phụ thuộc hiệu lực cache DNS, trạng thái backend và cơ chế runtime.

### 3.4. Bảng so sánh

| Câu hỏi | Hostname upstream tĩnh | Hostname có **resolve** |
| --- | --- | --- |
| Có dùng DNS để tìm IP? | Có, khi nạp cấu hình | Có, với resolver runtime |
| Tự theo dõi A/AAAA thay đổi khi đang chạy? | Không theo cơ chế resolve động | Có, khi đủ điều kiện hỗ trợ |
| Có cần **zone**? | Không bắt buộc chỉ để khai báo upstream tĩnh | **Bắt buộc** |
| Có cần chỉ thị **resolver** cho cách này? | Không nhất thiết cho tra cứu lúc nạp | **Bắt buộc** |
| Có phải phiên bản nào cũng hỗ trợ? | Khai báo hostname tĩnh đã tồn tại lâu | **Không**, phải kiểm tra version/edition/build |
| Khi DNS thay đổi có bảo đảm không gián đoạn? | Không | Cũng **không**; cập nhật DNS không bằng health check hay live migration |
| Nginx có biết response backend đúng nghiệp vụ? | Không | Không |

## 4. Điều kiện quan trọng nhất: phiên bản và edition Nginx

Không nên sao chép **server ... resolve** vào cấu hình production trước khi biết **binary đang chạy hỗ trợ gì**.

### 4.1. Mốc phiên bản cần ghi nhớ

Theo tài liệu và thông báo phát hành chính thức của Nginx:

- Tham số **resolve** trên **server** trong HTTP upstream đã tồn tại từ trước nhưng **trước Nginx 1.27.3 chỉ có trong gói thương mại NGINX Plus**.
- Từ **Nginx Open Source 1.27.3** (phát hành ngày **26/11/2024**), tham số **server ... resolve** được cung cấp trong bản mã nguồn mở.
- Chỉ thị **resolver** và **resolver_timeout** đặt **ngay trong upstream** cũng được đưa vào nhánh Nginx Open Source từ **1.27.3**.
- Chỉ thị **zone** của HTTP upstream được giới thiệu từ **1.9.0** và bản thân zone **không đồng nghĩa** binary có hỗ trợ resolve.

Vì vậy, ví dụ như **Nginx OSS 1.26.x** có thể hỗ trợ **zone** nhưng **không chấp nhận tham số resolve** trong HTTP upstream. Một bản NGINX Plus cũ hơn có thể hỗ trợ resolve theo quyền tính năng khác.

**Không đánh đồng Nginx Open Source, NGINX Plus và bản phân phối có bản vá tùy chỉnh.** Phiên bản, gói cài và binary thực sự của dịch vụ quyết định tính năng. Tài liệu công bố phiên bản hỗ trợ chỉ là bước đầu; **nginx -t** trên cấu hình thực tế vẫn cần thiết.

### 4.2. Cách kiểm tra

~~~bash
# Xem thông tin phiên bản.
nginx -v

# Xem phiên bản, đường dẫn config và các tùy chọn build.
nginx -V

# Kiểm tra cú pháp, ngữ cảnh và tính hợp lệ của toàn cấu hình.
sudo nginx -t

# In cấu hình sau include nếu cần chẩn đoán.
sudo nginx -T
~~~

Thông tin **nginx -V** thường được ghi ra stderr; nếu muốn giữ cả stdout/stderr trong một lệnh khi thử nghiệm:

~~~bash
nginx -V 2>&1
~~~

Kiểm tra trong Docker/Kubernetes phải thực hiện **ở đúng container/image chạy Nginx**. Việc laptop quản trị có Nginx 1.27.3 không chứng minh container production đang dùng cùng binary.

Nếu dịch vụ sử dụng đường dẫn Nginx tùy chỉnh hoặc nhiều binary cùng tồn tại, cần xác minh **lệnh kiểm tra và tiến trình phục vụ request trỏ cùng bản cài**. Không dựa riêng vào output của một lệnh chạy ở môi trường khác.

### 4.3. Dấu hiệu phiên bản chưa hỗ trợ

Với một bản Nginx OSS chưa hỗ trợ tham số **resolve** trong upstream, lỗi khi chạy **nginx -t** có thể có dạng:

~~~text
nginx: [emerg] invalid parameter "resolve" in ...
nginx: configuration file ... test failed
~~~

Thông báo cụ thể còn phụ thuộc phiên bản và vị trí cấu hình. Nếu lỗi **"resolver" directive is not allowed here**, hãy kiểm tra **version và context**: chỉ thị resolver trong upstream là khả năng khác với resolver ở cấp http.

Không dùng cách “sửa” là xóa **zone** rồi vẫn giữ **resolve**. Hãy kiểm tra đủ cả ba thành phần, rồi chọn một phương án phù hợp với binary đang chạy.

## 5. Ba thành phần bắt buộc cho DNS động trong upstream

### 5.1. server <host>:<port> resolve

~~~nginx
upstream app_pool {
    zone app_pool 128k;

    server api.internal.example:8080 resolve;
}
~~~

**resolve** là tham số của **server** trong upstream, không phải một directive tách rời trong location. Nó chỉ có ý nghĩa khi địa chỉ backend là **tên cần DNS phân giải**, không phải khi đã cố định IP literal.

**Sai ý định:**

~~~nginx
upstream app_pool {
    # Không có ý nghĩa giám sát DNS cho một IP cố định.
    server 10.20.1.11:8080;
}
~~~

Dùng IP literal là hợp lý khi backend thật sự có địa chỉ tĩnh. Nhưng nếu mục tiêu là tự theo dõi thay đổi của một tên, phải giữ hostname trong tham số server và dùng resolve có hỗ trợ.

### 5.2. zone <name> <size>

~~~nginx
upstream app_pool {
    zone app_pool 128k;
    server api.internal.example:8080 resolve;
}
~~~

**zone** tạo một vùng shared memory giữ cấu hình và trạng thái runtime của upstream group, dùng chung giữa các worker trong **một Nginx instance**. Cơ chế cập nhật danh sách peer khi DNS thay đổi cần cấu trúc dữ liệu có thể điều chỉnh và chia sẻ giữa worker.

Những điều zone **không** làm:

- Không tự truy vấn DNS.
- Không tự sinh cơ chế active HTTP health-check.
- Không sao chép dữ liệu session của ứng dụng giữa các backend.
- Không đồng bộ trạng thái qua hai Nginx container/pod/VM khác nhau.
- Không làm keepalive connection cũ tự “di chuyển” tới IP mới.

**128k** là kích thước minh họa, không phải giá trị bắt buộc. Số lượng peer, bản ghi trả về và tính năng sử dụng ảnh hưởng nhu cầu bộ nhớ. Nếu **nginx -t** hoặc runtime báo cấp phát không đủ, xem lỗi và điều chỉnh theo số liệu.

### 5.3. resolver <DNS-server>

Cách khai báo ở **http**:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }
}
~~~

Cách khai báo **trực tiếp trong upstream** trên bản có hỗ trợ (Nginx Open Source **1.27.3+**):

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;
        resolver 10.20.0.53 valid=30s ipv6=off;
        resolver_timeout 5s;

        server api.internal.example:8080 resolve;
    }
}
~~~

Điểm phân biệt:

- **resolver** ở **http** có thể phục vụ nhiều upstream group được cấu hình phù hợp.
- **resolver** trong **upstream** gắn với nhóm cụ thể; khả năng khai báo ở đây phụ thuộc phiên bản/edition.
- **resolver** ở **server** hoặc **location** có mục đích theo ngữ cảnh HTTP core, ví dụ một số trường hợp **proxy_pass** có biến. Không mặc nhiên suy ra khai báo resolver ở một location bất kỳ sẽ được dùng bởi một upstream group tách biệt.
- **resolver_timeout** quy định timeout tra cứu tên theo cơ chế resolver, **khác** với **proxy_connect_timeout** khi mở kết nối tới IP backend.

Nếu môi trường có nhiều DNS server phù hợp, có thể khai báo chúng trong resolver. Chúng phải được phép truy cập từ Nginx và được bảo vệ theo chính sách mạng.

### 5.4. Bộ ba tối thiểu

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

**Chỉ khi version hỗ trợ + có zone + có resolver + tên DNS phân giải được**, Nginx mới có cơ sở để duy trì địa chỉ upstream theo DNS động. Ngoài ra backend vẫn cần lắng nghe đúng port, có đường mạng và giao thức phù hợp.

## 6. Ví dụ thực hành: reverse proxy hỗ trợ DNS thay đổi

Ví dụ này dùng hai nhóm upstream để thấy việc kết hợp một backend động và một backend dự phòng có IP tĩnh.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # Thay bằng DNS resolver nội bộ được quản trị.
    resolver 10.20.0.53 valid=20s ipv6=off;
    resolver_timeout 5s;

    log_format dns_upstream
        'client=$remote_addr host=$host request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect=$upstream_connect_time '
        'response=$upstream_response_time '
        'total=$request_time';

    upstream api_pool {
        zone api_pool 256k;
        least_conn;

        # Địa chỉ được cập nhật từ DNS khi có thay đổi.
        server api.internal.example:8080 resolve max_fails=2 fail_timeout=10s;

        # IP tĩnh trong ví dụ lab; không phải DNS fallback tự động.
        server 10.20.1.99:8080 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name gateway.example.test;

        access_log /var/log/nginx/dns-upstream.log dns_upstream;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_pass http://api_pool;
        }
    }
}
~~~

**Giả định của ví dụ:** Nginx hỗ trợ **resolve**, DNS **10.20.0.53** quản lý tên **api.internal.example**, backend ở **:8080** phục vụ HTTP, các địa chỉ mạng kết nối được và đường dẫn log có quyền ghi.

**Không hiểu server 10.20.1.99 là server backup theo cấu hình trên.** Hai dòng server đều là peer có thể nhận tải theo thuật toán **least_conn**. Nếu muốn cơ chế dự phòng chỉ nhận request khi peer chính không khả dụng, phải nghiên cứu và kiểm tra tham số **backup** cùng tính tương thích của thuật toán/phiên bản.

### 6.1. Khi DNS trả về nhiều A records

Giả sử DNS trả:

~~~text
api.internal.example.  30 IN A  10.20.1.21
api.internal.example.  30 IN A  10.20.1.22
api.internal.example.  30 IN A  10.20.1.23
~~~

Một hostname tương ứng với nhiều địa chỉ IP có thể tạo **nhiều peer** trong upstream. Khi kết quả DNS thay đổi, Nginx có thể cập nhật tập peer được quản lý bởi tham số **resolve**.

Nó **không tự chứng minh ba IP đều khỏe**. Nếu một IP bị lỗi kết nối, Nginx xử lý theo các điều kiện thất bại, retry và trạng thái peer. Bản ghi DNS cũng không trực tiếp phản ánh số CPU/connection thực của mỗi backend.

### 6.2. Lựa chọn thuật toán

Các phương pháp như round robin mặc định hoặc **least_conn** vẫn quyết định chọn peer trong tập địa chỉ hiện có. **resolve** cập nhật tập địa chỉ; nó **không phải một thuật toán cân bằng tải mới**.

Nếu dùng **ip_hash** hay **hash ... consistent**, thay đổi tập địa chỉ do DNS có thể ảnh hưởng khóa được gán sang peer. “Không cần reload” không có nghĩa session affinity không đổi hoặc WebSocket đang mở tự chuyển sang IP mới.

### 6.3. Các kết nối đang mở

Một kết nối HTTP keepalive, WebSocket hoặc một response streaming đã thiết lập đến IP cũ không được bảo đảm **tự chuyển sang IP mới** khi DNS đổi. DNS động chủ yếu ảnh hưởng quyết định mở/định tuyến **các kết nối hoặc request tiếp theo** theo khả năng của upstream module.

Nếu backend cũ bị dừng ngay khi DNS đổi, các kết nối đang hoạt động có thể bị ngắt. Quy trình rollout cần thời gian drain, readiness, graceful shutdown và khả năng reconnect ở ứng dụng.

## 7. DNS TTL, valid và resolver_timeout

Ba khái niệm dễ bị nhầm:

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **TTL của bản ghi DNS** | 30 giây | Do DNS response cung cấp; là thời gian hợp lệ để cache câu trả lời theo cơ chế DNS. |
| **resolver ... valid=20s** | 20 giây | Cho phép Nginx ghi đè thời gian hợp lệ của DNS answer trong cache resolver. |
| **resolver_timeout 5s** | 5 giây | Giới hạn thời gian phân giải tên, **không phải** thời gian một IP backend được giữ. |

Theo mặc định, Nginx resolver sử dụng **TTL của câu trả lời DNS** để quyết định thời hạn cache. Tham số **valid** có thể ghi đè giá trị đó.

Ví dụ:

~~~nginx
resolver 10.20.0.53 valid=30s ipv6=off;
resolver_timeout 5s;
~~~

Không nên mô tả **valid=30s** là “Nginx query DNS chính xác mỗi 30 giây cho mỗi request”. Đây là **thời gian hiệu lực cache**; truy vấn mới diễn ra khi cần tra cứu/cập nhật theo cơ chế resolver. Thay đổi ở DNS server có thể không được Nginx thấy ngay trong khoảng kết quả cũ còn hiệu lực.

### 7.1. Khi valid quá dài

Nếu backend đổi IP nhanh nhưng Nginx vẫn coi câu trả lời cũ hợp lệ lâu, request mới có thể tiếp tục thử IP cũ. Một giá trị **valid** dài hơn TTL thực tế có thể khiến dữ liệu địa chỉ tồn tại trong cache lâu hơn ý định của hệ thống discovery.

### 7.2. Khi valid quá ngắn

Giá trị ngắn có thể giúp Nginx nhận thay đổi sớm hơn, nhưng tăng tần suất truy vấn DNS, phụ thuộc vào DNS resolver và áp lực vận hành. Nếu DNS nội bộ quá tải hoặc gián đoạn, một hệ thống thường xuyên cần tra cứu tên có thể gặp lỗi kết nối/định tuyến.

**Không có một TTL tối ưu chung.** Chọn theo tốc độ rollout, TTL do hệ thống cung cấp, SLA DNS, khả năng drain của backend và số lượng Nginx instance.

### 7.3. A/AAAA và IPv6

Nginx resolver có thể truy vấn cả **A (IPv4)** lẫn **AAAA (IPv6)**. Khi hệ thống không có đường IPv6 phù hợp:

~~~nginx
resolver 10.20.0.53 ipv6=off;
~~~

Giúp chỉ yêu cầu địa chỉ IPv4 từ resolver Nginx trong ngữ cảnh phù hợp. Không nên tắt IPv6 vô điều kiện: nếu backend dựa vào IPv6, cấu hình này có thể loại mất địa chỉ cần thiết. Tương tự, **ipv4=off** dành cho môi trường chỉ muốn IPv6 nếu phiên bản hỗ trợ.

### 7.4. DNS fail và kết quả rỗng

DNS có thể trả NXDOMAIN, kết quả không có A/AAAA mong muốn, phản hồi lỗi hoặc timeout. Khi không có địa chỉ backend khả dụng, Nginx có thể không chọn được peer và trả lỗi gateway; chi tiết phụ thuộc kết quả DNS, cache, cấu hình và phiên bản.

**resolve không phải chức năng “dùng IP cũ vô hạn khi DNS chết”.** Chính sách xử lý lỗi DNS phải được thử dưới tình huống mất resolver, đổi IP và backend không khỏe. Giám sát cả lỗi DNS lẫn kết nối upstream, thay vì chỉ đếm HTTP 502.

## 8. Một tên DNS có nhiều IP không giống DNS load balancer “hoàn hảo”

Giả sử dịch vụ **catalog.internal.example** có hai replica:

~~~text
A catalog.internal.example = 10.20.2.21
A catalog.internal.example = 10.20.2.22
~~~

Khi phân giải được nhiều địa chỉ, Nginx có thể tạo nhiều peer tương ứng. Nhưng tính ổn định phụ thuộc:

- **DNS có phản ánh danh sách replica hiện còn phục vụ không?**
- TTL và thời gian Nginx nhận thay đổi là bao lâu?
- Backend có thật sự healthy và ready khi bản ghi xuất hiện?
- Nginx xử lý connection lỗi, timeout và retry thế nào?
- Khi bản ghi bị xóa, kết nối đang mở có được drain không?
- Có nhiều Nginx instance cùng dùng những kết quả DNS tại các thời điểm khác nhau không?

Nếu hệ thống dùng service discovery của container orchestrator, cần phân biệt **DNS trả một VIP của Service** với **DNS trả IP từng endpoint/pod**. Chỉ trường hợp thứ hai mới có thể khiến Nginx thấy từng backend replica qua nhiều địa chỉ IP. Một VIP có thể tiếp tục cân bằng tải ở lớp mạng phía sau, còn Nginx chỉ thấy một địa chỉ upstream.

**Không suy ra** cứ dùng **resolve** là Nginx tự thấy mọi pod, tự loại pod chưa ready và cân bằng theo CPU. Cần hiểu DNS semantics của nền tảng cụ thể.

## 9. Docker, Kubernetes và các môi trường triển khai

### 9.1. Docker: DNS resolver phải ở trong network namespace đúng

Khi Nginx chạy trong container trên một Docker user-defined network, các tên dịch vụ/container có thể được phân giải qua DNS nội bộ. Một ví dụ thường gặp là **127.0.0.11**, nhưng điều đó **không phải địa chỉ DNS chung cho mọi Nginx hoặc mọi mạng**.

~~~nginx
http {
    # Chỉ minh họa khi container thực sự có resolver này.
    resolver 127.0.0.11 valid=10s ipv6=off;

    upstream api_pool {
        zone api_pool 128k;
        server api:3000 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

Cấu hình trên chỉ có ý nghĩa nếu hostname **api** phân giải được và cổng **3000** phục vụ ứng dụng trên network mà Nginx nhìn thấy. **127.0.0.1** trong container Nginx không phải backend của container khác.

Nếu dùng Docker Compose, một service name có thể được phân giải bởi DNS của môi trường; vẫn phải kiểm tra loại bản ghi và hành vi khi replica bị tạo/xóa. Không mặc định một tên Compose luôn trả đầy đủ IP replica theo cùng một cách trên mọi driver hoặc chế độ triển khai.

### 9.2. Kubernetes: Service DNS và Headless Service khác nhau

Trong Kubernetes, DNS name kiểu:

~~~text
api.default.svc.cluster.local
~~~

thường liên quan một Service. Với **ClusterIP Service**, DNS có thể trả VIP của Service và Kubernetes mạng phía sau thực hiện phân phối đến pod. **resolve** khi đó theo dõi VIP; nếu VIP không đổi, Nginx không nhận cập nhật từng pod từ bản ghi ấy.

Với **Headless Service**, DNS có thể trả địa chỉ của các endpoint/pod phù hợp. Khi các endpoint thay đổi, **resolve** có thể cập nhật nhiều IP, nhưng cần hiểu readiness, TTL, giới hạn DNS response và cơ chế mạng.

Không mặc định tên/namespace/VIP ở ví dụ tồn tại trong cụm thật. DNS server cho Nginx trong pod phải được cấu hình theo thông tin thực tế của cụm, và policy mạng phải cho phép Nginx truy vấn DNS cũng như kết nối backend.

### 9.3. Một VM hoặc bare metal

Với VM/bare metal, có thể dùng DNS nội bộ tổ chức:

~~~nginx
resolver 10.20.0.53 valid=30s;
~~~

Nhưng máy chủ DNS phải có khả năng trả lời từ network của Nginx; **getent hosts** thành công qua hệ thống resolver không bảo đảm một DNS server chỉ định trong chỉ thị **resolver** cũng hoạt động. Cần đối chiếu **DNS của OS** với **DNS runtime mà Nginx dùng**.

## 10. Phân biệt resolve trong upstream với proxy_pass chứa biến

Có hai cách hay bị trộn vào nhau.

### 10.1. Dùng resolve với upstream group

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream app_pool {
        zone app_pool 128k;
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Ưu điểm khái niệm:

- Giữ backend trong một **upstream group** được khai báo rõ.
- Dùng cơ chế chọn peer, weight và giới hạn/trạng thái upstream được hỗ trợ.
- Theo dõi thay đổi IP hostname ngay trong nhóm, khi phiên bản hỗ trợ **resolve**.

### 10.2. Dùng một biến trong proxy_pass

Một mẫu khác dùng resolver runtime:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    server {
        listen 8080;

        location /api/ {
            set $target "api.internal.example:8080";

            proxy_set_header Host $host;
            proxy_pass http://$target;
        }
    }
}
~~~

Trong trường hợp **proxy_pass** chứa biến, Nginx có thể phân giải hostname được tính tại runtime thông qua **resolver** nếu tên đó không khớp một upstream group đã khai báo. Mẫu này có hành vi riêng về phân giải và **đặc biệt về URI khi proxy_pass có phần path kết hợp biến**.

**Đừng xem hai cách hoàn toàn tương đương.** Dùng biến trong proxy_pass không tự tạo một upstream group có các server/weight/health state giống cấu hình đầu tiên. Khi cân bằng nhiều replica và cần quản lý trạng thái peer, upstream group với **zone + resolve** thường diễn đạt rõ ý định hơn nếu phiên bản hỗ trợ.

### 10.3. Cẩn thận với URI

~~~nginx
location /api/ {
    proxy_pass http://app_pool;
}
~~~

Thông thường giữ URI gốc khi không có phần URI thay thế và chưa rewrite.

~~~nginx
location /api/ {
    proxy_pass http://app_pool/;
}
~~~

Với location prefix **/api/** và URI thay thế **/** trong proxy_pass, backend thông thường nhận path không có prefix **/api/**.

Khi **proxy_pass chứa biến**, các quy tắc xây dựng URI có khác biệt đáng kể: nếu có URI được chỉ rõ trong chỉ thị, nó có thể được chuyển **nguyên dạng** thay cho URI mà client mong đợi. Vì vậy không thêm dấu **/** hoặc biến URI theo thói quen; hãy kiểm tra request path thực tế ở backend.

## 11. Cân bằng tải, peer health và xử lý lỗi vẫn là công việc riêng

**resolve** giải quyết **đích đang có địa chỉ IP nào theo DNS**, không đảm bảo địa chỉ ấy phục vụ đúng ứng dụng.

Ví dụ:

~~~nginx
http {
    resolver 10.20.0.53 valid=15s;

    upstream app_pool {
        zone app_pool 256k;

        server api.internal.example:8080 resolve
               max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Có một số giới hạn:

1. DNS có thể trả IP mới trước khi backend hoàn toàn ready.
2. **max_fails/fail_timeout** là cơ chế thất bại thụ động trong những điều kiện được Nginx tính là unsuccessful attempts, không phải active health check.
3. Với chỉ một peer khả dụng, retry không thể tạo thêm backend; đặc biệt nhóm chỉ có một server có các quy tắc riêng về đánh dấu lỗi.
4. Nếu request body đã stream tới backend hoặc response đã bắt đầu gửi client, Nginx có thể không thể thử backend khác.
5. POST/PATCH có tác dụng phụ cần thiết kế idempotency; bật retry status tùy ý có thể tạo giao dịch trùng.

### 11.1. Còn keepalive và WebSocket?

Các connection upstream đang tồn tại có vòng đời của riêng chúng. Nếu IP DNS thay đổi:

- Request mới có thể được chọn peer thuộc tập địa chỉ mới khi Nginx refresh.
- Connection keepalive cũ, WebSocket đang hoạt động hoặc gRPC stream chưa chắc tiếp tục được khi pod cũ bị dừng.
- Không có cơ chế tự chuyển một luồng WebSocket đã mở sang backend mới mà giữ nguyên session.
- Cần phối hợp rolling deployment, graceful drain và reconnect/resume ở client/ứng dụng.

Đối với **grpc_pass**, hãy đọc quy tắc của gRPC upstream module và cấu hình HTTP/2 tương ứng; không copy nguyên **proxy_pass** HTTP sang location gRPC rồi giả định mọi hành vi giống nhau.

## 12. TLS upstream, SNI và DNS: tránh nhầm ba tên

Nếu Nginx kết nối đến backend HTTPS bằng tên DNS:

~~~nginx
http {
    resolver 10.20.0.53 valid=30s;

    upstream secure_api {
        zone secure_api 128k;
        server api.internal.example:8443 resolve;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass https://secure_api;

            # Host HTTP mà backend nhận.
            proxy_set_header Host api.internal.example;

            # Tên TLS dùng để SNI và xác minh chứng chỉ.
            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.example;
            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        }
    }
}
~~~

Ví dụ giả định backend có chứng chỉ hợp lệ cho **api.internal.example**, được CA trong tệp **internal-ca.pem** ký, và người chạy Nginx có quyền đọc tệp. Khi dùng URL **https://secure_api**, tên upstream group **secure_api** không nhất thiết là tên nằm trong chứng chỉ backend. Vì vậy **proxy_ssl_name** được đặt rõ để xác minh đúng tên DNS thực tế.

Phân biệt:

| Tên / dữ liệu | Vai trò |
| --- | --- |
| **api.internal.example** trong server upstream | Tên được DNS giải thành IP để kết nối. |
| **secure_api** | Tên nhóm upstream nội bộ của Nginx. |
| **Host: api.internal.example** | HTTP Host header gửi ứng dụng backend. |
| **proxy_ssl_name api.internal.example** | Tên TLS dùng cho kiểm tra chứng chỉ/SNI khi bật tương ứng. |
| **10.20.1.27** | Một IP thực tế có thể được Nginx kết nối tới. |

**Cập nhật IP không thay thế xác minh danh tính server.** DNS nội bộ không tự bảo đảm backend đúng dịch vụ hoặc chứng chỉ hợp lệ. Tránh tắt **proxy_ssl_verify** để che lỗi chứng chỉ khi đưa vào production.

## 13. Bảo mật của resolver và tên backend

Vì Nginx dùng DNS để quyết định đích kết nối, resolver phải được xem là một thành phần của **ranh giới tin cậy**.

### 13.1. Dùng DNS server đáng tin

Tài liệu Nginx khuyến nghị dùng resolver trên mạng nội bộ được bảo vệ để hạn chế nguy cơ DNS spoofing. Cần kiểm soát DNS server, network ACL, quyền thay đổi bản ghi và cơ chế giám sát.

Nếu một tác nhân không đáng tin có thể thay A/AAAA của backend sang địa chỉ khác, Nginx có thể gửi dữ liệu request, Authorization header hoặc nội dung nhạy cảm tới một đích không mong muốn. TLS upstream với xác minh hostname có thể giúp giảm rủi ro giả mạo dịch vụ khi triển khai đúng.

### 13.2. Tránh hostname tùy ý do client điều khiển

Không lấy giá trị **Host**, query parameter hoặc header tùy ý rồi ghép trực tiếp vào proxy_pass để phân giải IP và kết nối backend:

~~~nginx
# Ví dụ KHÔNG AN TOÀN nếu $http_x_target_host do client kiểm soát.
# proxy_pass http://$http_x_target_host;
~~~

Đây có thể tạo rủi ro **SSRF** hoặc chuyển request tới địa chỉ trong mạng nội bộ ngoài ý muốn. Danh sách backend nên do cấu hình hoặc service discovery đáng tin quản lý; nếu cần chọn dịch vụ động, phải dùng allowlist và chính sách kiểm tra địa chỉ/đích.

### 13.3. DNS pinning và địa chỉ đã đổi

Một hệ thống có kiểm tra hostname nhưng cho phép DNS thay đổi tới IP cấm vẫn có thể gặp rủi ro nếu không kiểm soát được **dải mạng backend được phép kết nối**. Tính năng **resolve** không tự lọc mọi IP private/public theo chính sách ứng dụng. Khi cần, thực hiện kiểm soát egress ở mạng/container cùng xác minh TLS.

## 14. Bài lab: kiểm tra cập nhật IP mà không reload Nginx

Lab này nhằm chứng minh khác biệt giữa upstream tĩnh và upstream có **resolve**. Các bước mô tả một môi trường **được quản trị riêng**, không yêu cầu thay bản ghi DNS production.

### 14.1. Điều kiện chuẩn bị

- Một binary **Nginx có hỗ trợ tham số resolve trong HTTP upstream**. Với Open Source, kiểm tra ít nhất mốc **1.27.3** và các bản phát hành phù hợp sau đó; với NGINX Plus kiểm tra tính năng của gói cụ thể.
- Một DNS server lab truy cập được từ Nginx, ví dụ **10.20.0.53**.
- Tên **api.lab.internal** với bản ghi **A** có thể thay đổi.
- Hai backend HTTP thật hoặc mô phỏng, cùng lắng nghe cổng **9000** trên IP **10.20.1.11** và **10.20.1.27**.
- Hai backend trả một định danh dễ nhận biết như **backend=old** và **backend=new** ở **/whoami**.
- Các listener, firewall, filesystem log và quyền thực thi phù hợp.

Sơ đồ:

~~~text
                         DNS: api.lab.internal
                           A = 10.20.1.11
                                  |
                                  v
curl --> Nginx :8080 --> 10.20.1.11:9000  (old)
                    \-> 10.20.1.27:9000  (new, sau đổi DNS)
~~~

Các địa chỉ **10.20.0.53**, **10.20.1.11**, **10.20.1.27** là ví dụ nội bộ. Hãy dùng địa chỉ thực sự được cấp trong lab. Nếu không có quyền điều khiển DNS hoặc backend, có thể đọc hiểu bài mà không chạy phép thử đổi DNS.

### 14.2. Cấu hình Nginx lab

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    # DNS do lab quản lý.
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    log_format dns_lab
        'request="$request" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" total=$request_time';

    upstream dynamic_nodes {
        zone dynamic_nodes 128k;
        server api.lab.internal:9000 resolve;
    }

    upstream static_nodes {
        server api.lab.internal:9000;
    }

    server {
        listen 8080;
        server_name dns.lab.test;

        access_log /var/log/nginx/dns-lab.log dns_lab;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location /dynamic/ {
            proxy_set_header Host api.lab.internal;
            proxy_connect_timeout 2s;
            proxy_pass http://dynamic_nodes/;
        }

        location /static/ {
            proxy_set_header Host api.lab.internal;
            proxy_connect_timeout 2s;
            proxy_pass http://static_nodes/;
        }
    }
}
~~~

Cả **/dynamic/whoami** và **/static/whoami** đều được chuyển thành path **/whoami** ở backend, vì **proxy_pass** có URI thay thế **/** sau tên upstream.

Những giới hạn của lab:

- Hai nhóm dùng chung DNS name nhưng **chỉ dynamic_nodes có resolve**.
- **valid=5s** giúp thời gian quan sát DNS ngắn hơn trong lab; không tự bảo đảm cập nhật chính xác sau 5 giây.
- Nếu DNS ban đầu trả nhiều IP, kết quả lựa chọn backend sẽ khác so với bài chỉ có một bản ghi; hãy kiểm soát nội dung zone DNS.
- Không dùng một lần **nginx -s reload** sau khi đổi DNS nếu mục tiêu là xác định **dynamic_nodes tự refresh**. Reload có thể phân giải lại cả nhóm tĩnh và làm hỏng phép so sánh.
- Bài học không yêu cầu thay đổi upstream ở production hoặc cố tình gián đoạn backend của người dùng.

### 14.3. Kiểm tra version và cấu hình

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

**nginx -t** phải thành công trước khi reload. **nginx -T** có thể hiển thị token, chứng chỉ hoặc giá trị nhạy cảm trong cấu hình; rà soát khi chia sẻ đầu ra. Nếu đang dùng container, chạy lệnh ở đúng môi trường của Nginx, không phải trên máy quản trị khác.

### 14.4. Kiểm tra DNS từ môi trường Nginx

Nếu có **dig**:

~~~bash
# Truy vấn DNS server mà Nginx đã được cấu hình để dùng.
dig @10.20.0.53 api.lab.internal A +noall +answer

# Kiểm tra AAAA nếu môi trường dùng IPv6.
dig @10.20.0.53 api.lab.internal AAAA +noall +answer
~~~

Nếu không có dig, dùng công cụ DNS sẵn có trong môi trường. Một phép thử **getent hosts** qua resolver của OS có thể hữu ích, nhưng không đồng nghĩa với truy vấn tới **10.20.0.53** mà Nginx dùng.

### 14.5. Gửi request trước khi đổi DNS

~~~bash
curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/dynamic/whoami

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/static/whoami

sudo tail -f /var/log/nginx/dns-lab.log
~~~

Nếu DNS ban đầu chỉ trả **10.20.1.11**, hai request có thể đều cho **backend=old**, với log **upstream=10.20.1.11:9000**.

### 14.6. Đổi bản ghi rồi quan sát, không reload

Tại DNS server **lab**, đổi:

~~~text
api.lab.internal.  IN A  10.20.1.11
~~~

thành:

~~~text
api.lab.internal.  IN A  10.20.1.27
~~~

Giữ backend mới **10.20.1.27:9000** sẵn sàng. Không restart/reload Nginx trong giai đoạn quan sát. Sau khi DNS cập nhật và khoảng cache phù hợp trôi qua, lặp lại:

~~~bash
dig @10.20.0.53 api.lab.internal A +noall +answer

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/dynamic/whoami

curl -i -H 'Host: dns.lab.test' \
  http://127.0.0.1:8080/static/whoami

sudo tail -f /var/log/nginx/dns-lab.log
~~~

**Kỳ vọng trong lab được kiểm soát:**

| Nhóm | Trước đổi DNS | Sau đổi DNS, không reload |
| --- | --- | --- |
| **dynamic_nodes** có zone/resolve | Kết nối **10.20.1.11:9000** | Có thể chuyển các request mới sang **10.20.1.27:9000** khi DNS được refresh. |
| **static_nodes** không có resolve | Kết nối **10.20.1.11:9000** | Thường tiếp tục giữ địa chỉ đã phân giải lúc nạp cấu hình. |

Sự kiện quan trọng không chỉ là response body, mà còn là **$upstream_addr** chứng minh Nginx thực sự kết nối tới IP nào. Nếu DNS server đã đổi nhưng log vẫn dùng IP cũ, cần kiểm tra TTL/cache, đúng resolver, đúng config/instance và thời điểm kết nối.

### 14.7. Phép thử kiểm soát bằng reload

Sau khi hoàn tất quan sát dynamic update, có thể thử reload trong môi trường lab rồi so sánh:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Khi reload, **static_nodes** có thể được phân giải lại sang IP mới. Điều đó **không có nghĩa static_nodes có runtime resolve**; nó chỉ chứng minh reload làm cấu hình được nạp lại.

## 15. Quan sát DNS và upstream bằng log

Một log format phục vụ troubleshooting:

~~~nginx
http {
    log_format upstream_dns_trace
        'host=$host request="$request" '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_response_time="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-dns-trace.log upstream_dns_trace;
}
~~~

Ý nghĩa:

| Biến | Cách dùng |
| --- | --- |
| **$upstream_addr** | Địa chỉ IP/port đã được Nginx thử hoặc sử dụng; có thể là nhiều địa chỉ khi retry. |
| **$upstream_status** | Status của upstream tương ứng với các lần thử. |
| **$upstream_connect_time** | Thời gian kết nối đến backend. |
| **$upstream_response_time** | Thời gian nhận response upstream. |
| **$request_time** | Thời gian request tại Nginx. |
| **$status** | Status cuối Nginx trả về client. |

**Access log không hiển thị trực tiếp mọi truy vấn DNS và toàn bộ cache resolver.** Để xác minh thay đổi DNS, cần kết hợp:

1. Kết quả **dig** hoặc công cụ DNS tới đúng resolver.
2. **$upstream_addr** qua từng request.
3. Error log khi name resolution hoặc kết nối thất bại.
4. Tình trạng backend và bản ghi rollout/service discovery.
5. Cấu hình **nginx -T** để xác nhận hostname, zone, resolver và location.

Nếu một request được retry qua hai IP, **$upstream_addr** có thể chứa hai địa chỉ. Đừng nhìn địa chỉ cuối rồi bỏ qua backend đã thất bại trước đó.

### 15.1. DNS query logs và Nginx resolver logs

Khi DNS server cung cấp query log, đối chiếu thời điểm Nginx truy vấn tên và câu trả lời được trả. Điều này hữu ích khi Nginx không chuyển IP như kỳ vọng. Bật debug log Nginx chỉ khi có nhu cầu, binary hỗ trợ và có khả năng giới hạn dung lượng/thông tin nhạy cảm.

**Không log Authorization, Cookie hoặc dữ liệu cá nhân không cần thiết** chỉ để chứng minh runtime DNS. Địa chỉ IP có thể là dữ liệu cá nhân; cần kiểm soát thời gian lưu và quyền truy cập.

## 16. Bảng sự cố thường gặp

| Dấu hiệu | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| **invalid parameter "resolve"** ở **nginx -t** | Bản Open Source cũ hoặc binary/build không hỗ trợ tính năng | **nginx -V** đúng môi trường, kiểm tra mốc **1.27.3**/edition/gói. |
| **"resolver" directive is not allowed here** | Đặt resolver trong upstream trên phiên bản chưa hỗ trợ hoặc sai ngữ cảnh | Kiểm tra version; thử resolver ở **http** nếu phù hợp. |
| Cấu hình **resolve** nhưng thiếu zone | Chưa có shared memory cho upstream group | Thêm **zone** trong đúng khối upstream và kiểm tra kích thước. |
| **no resolver defined to resolve ...** | Thiếu resolver cho tên động ở ngữ cảnh tương ứng | Cấu hình resolver ở **http** hoặc **upstream** được hỗ trợ. |
| DNS hệ điều hành trả đúng IP, Nginx không cập nhật | Resolver trong Nginx dùng server khác hoặc cache chưa hết hạn | Query tới đúng resolver, xem **valid**, TTL, config hiệu lực. |
| DNS đã đổi nhưng **$upstream_addr** vẫn là IP cũ | Dùng upstream tĩnh hoặc chưa đến thời điểm refresh; sai Nginx instance | So cấu hình **server ... resolve**, zone, resolver, log và thời điểm đổi DNS. |
| **502/504** sau rollout | Backend cũ ngừng trước khi DNS cập nhật; backend mới chưa ready hoặc network lỗi | Kiểm tra readiness, DNS TTL, port, route, lỗi connect/timeout. |
| DNS trả AAAA nhưng backend không kết nối được | Mạng IPv6 chưa hoạt động hoặc route/ACL sai | Kiểm tra AAAA, kết nối IPv6, cân nhắc **ipv6=off** khi phù hợp. |
| Cập nhật IP nhưng session bị mất | Backend mới không có session state cũ | Session store chung, drain kết nối và cơ chế reconnect. |
| WebSocket đang mở vẫn đứt khi pod cũ biến mất | DNS động không live-migrate kết nối đã thiết lập | Graceful shutdown, reconnect/resume ở client và backend. |
| Số backend thực tế không bằng số DNS A records mong đợi | DNS trả VIP thay vì endpoint, cache hoặc service discovery khác | Phân biệt ClusterIP/headless, xem A/AAAA từ resolver. |
| Tăng zone size không sửa lỗi tên DNS | Zone không phải resolver hoặc đang sai IP/port | Kiểm tra resolver, bản ghi và đường mạng. |
| HTTPS upstream lỗi certificate sau đổi IP | SNI/tên xác minh/cert hoặc CA không khớp | Kiểm tra **proxy_ssl_name**, **proxy_ssl_server_name**, **proxy_ssl_verify**. |
| Sau reload cấu hình cũ vẫn chạy | Reload thất bại, nhầm binary hoặc đang gọi instance khác | **nginx -t**, error log, PID/service manager, container image. |
| Một số request vào IP cũ, một số vào IP mới | Cache/refresh chưa đồng nhất qua nhiều instance hoặc kết nối cũ còn sống | Log theo Nginx pod, theo thời gian, kiểm tra TTL và connection drain. |

### Quy trình chẩn đoán có thứ tự

1. **Phiên bản nào thực sự đang chạy?** Xem **nginx -V** từ đúng container/host.
2. **Cú pháp có được hỗ trợ?** Chạy **nginx -t**; không sửa theo phỏng đoán nếu lệnh báo lỗi.
3. **Request đi qua đúng upstream chưa?** Kiểm tra server_name, location và proxy_pass.
4. **Upstream có zone và server ... resolve chưa?** Xem cấu hình hiệu lực bằng **nginx -T**.
5. **resolver có thật sự truy cập được?** Query DNS server đã khai báo, kiểm tra firewall/network.
6. **TTL/valid đã cho phép kết quả mới xuất hiện chưa?** Xác minh thời điểm và bản ghi A/AAAA.
7. **Backend mới đã ready, đúng port và giao thức chưa?** Thử endpoint thực từ môi trường Nginx.
8. **$upstream_addr cho thấy IP nào?** Kết hợp **$upstream_status** và error log.
9. **Có nhiều Nginx instance không?** Mỗi instance có cache/zone riêng.
10. **Có tác động session/streaming không?** Đánh giá connection drain, retry và cơ chế ứng dụng.

## 17. Bài tập thực hành và tự kiểm tra

### Bài 1. Tìm điều kiện thiếu

Một học viên viết:

~~~nginx
http {
    upstream api_pool {
        server api.internal.example:8080 resolve;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
~~~

Hãy chỉ ra các điều kiện còn thiếu trước khi dùng DNS động: **version**, **zone**, **resolver**, DNS name/port thực sự hoạt động và cách kiểm tra bằng **nginx -t**.

### Bài 2. Chọn vị trí resolver

Trên bản Nginx Open Source có hỗ trợ **1.27.3+**, hãy viết hai cấu hình tương đương về mục tiêu:

1. Đặt **resolver** trong **http**, upstream có **zone** và **server ... resolve**.
2. Đặt **resolver** trực tiếp trong **upstream**, upstream có **zone** và **server ... resolve**.

Giải thích lợi ích của việc dùng resolver theo từng nhóm và vì sao không đặt một resolver ở location bất kỳ rồi mặc định nó được upstream dùng.

### Bài 3. Phân tích TTL

DNS ban đầu trả **10.20.1.11** với TTL 60 giây. Nginx được cấu hình:

~~~nginx
resolver 10.20.0.53 valid=15s;
~~~

Sau 5 giây, DNS admin đổi bản ghi sang **10.20.1.27**. Tại sao request ngay sau thời điểm đổi vẫn có thể đến IP cũ? Khi nào có khả năng Nginx thấy IP mới? Vì sao không thể tính chính xác một mốc chuyển chỉ từ thời gian chạy lệnh đổi DNS?

### Bài 4. Kiểm tra hỗ trợ theo bản phát hành

Bạn thấy:

~~~text
nginx version: nginx/1.26.2
~~~

trên một Nginx Open Source cũ và cấu hình:

~~~nginx
upstream api_pool {
    zone api_pool 128k;
    server api.internal.example:8080 resolve;
}
~~~

Hãy giải thích vì sao **có zone** vẫn chưa đủ và trình tự nào giúp xác định lỗi **invalid parameter "resolve"**. Đưa ra hai phương án phù hợp: nâng cấp sang phiên bản có hỗ trợ hoặc chọn cách phân giải khác sau khi đánh giá kỹ hành vi của phương án ấy.

### Bài 5. So sánh static và dynamic

Thiết lập lab dùng cùng DNS name **api.lab.internal** ở hai upstream: một nhóm khai báo **resolve + zone**, một nhóm không khai báo resolve. Đổi A record từ IP cũ sang IP mới **mà không reload**. Hãy xác định phải ghi lại:

- Kết quả DNS từ resolver chỉ định.
- Thời điểm thay đổi và TTL/valid.
- **$upstream_addr** của request đi qua từng nhóm.
- HTTP response và error log tương ứng.
- Trạng thái kết nối backend cũ/mới.

Vì sao reload ngay sau khi đổi bản ghi làm hỏng phép thử so sánh?

### Bài 6. Kubernetes Service và tính khả dụng

Một Nginx pod trỏ tới **api.default.svc.cluster.local**. Hãy phân biệt kết quả khi đó là **ClusterIP Service** so với **Headless Service**. Với mỗi trường hợp, giải thích Nginx nhìn thấy VIP hay các IP endpoint, và vì sao Nginx không tự biết CPU của từng pod chỉ nhờ dùng resolve.

### Bài 7. HTTPS backend đổi IP

Backend HTTPS có chứng chỉ **api.internal.example**, DNS trỏ tới IP backend mới, còn cấu hình Nginx dùng tên upstream group **secure_api** trong proxy_pass. Hãy viết những phần cần thiết của **proxy_ssl_server_name**, **proxy_ssl_name**, **proxy_ssl_verify** và CA trust, rồi giải thích tại sao chỉ dùng **proxy_set_header Host** không kiểm tra được chứng chỉ TLS.

### Câu hỏi tự kiểm tra

1. **server ... resolve** có nhiệm vụ gì khác so với khai báo hostname tĩnh trong upstream?
2. Ba thành phần **resolve**, **resolver**, **zone** giữ vai trò khác nhau thế nào?
3. Nginx Open Source có mốc phiên bản nào mở hỗ trợ **resolve** trong HTTP upstream?
4. Chỉ thị **zone** đã có từ lâu có nghĩa mọi Nginx OSS hỗ trợ **resolve** không?
5. **resolver** được phép đặt trong upstream từ phiên bản Open Source nào?
6. **valid=30s** có khiến Nginx gửi truy vấn DNS cho từng request không?
7. **resolver_timeout** khác **proxy_connect_timeout** thế nào?
8. Khi DNS có nhiều A records, vì sao một hostname có thể đại diện nhiều peer?
9. Khi DNS đổi, WebSocket đang mở có tự chuyển tới IP mới không?
10. Khi dùng Service ClusterIP, vì sao Nginx có thể chỉ thấy một VIP?
11. Hai Nginx pod cùng dùng tên zone có chia sẻ cache DNS hoặc state trực tiếp với nhau không?
12. Vì sao **nginx -V**, **nginx -t**, kết quả DNS và **$upstream_addr** đều cần thiết khi chẩn đoán?
13. **resolve** có tự thực hiện HTTP health check hoặc bảo đảm backend mới ready không?
14. Điều gì có thể xảy ra nếu resolver DNS bị giả mạo hoặc hostname backend do client tùy ý điều khiển?

## 18. Kiến thức cần ghi nhớ

- **Hostname upstream tĩnh** thường được phân giải khi Nginx nạp cấu hình; đổi A/AAAA không đồng nghĩa mọi request ngay lập tức dùng IP mới.
- **server ... resolve** cho phép theo dõi thay đổi địa chỉ DNS và cập nhật upstream khi đang chạy, nhưng chỉ khi có **shared memory zone**, **resolver** và **phiên bản/edition hỗ trợ**.
- **Nginx Open Source từ 1.27.3** hỗ trợ tham số **resolve** và chỉ thị **resolver/resolver_timeout** trong HTTP upstream; các bản OSS cũ hơn cần phương án khác hoặc nâng cấp. Luôn xác minh bằng **nginx -V** và **nginx -t** trên đúng binary.
- **resolver valid** ảnh hưởng thời gian hiệu lực cache DNS; **resolver_timeout** giới hạn phân giải tên. Không nhầm với timeout kết nối backend hoặc chu kỳ polling cố định cho từng request.
- DNS có thể trả **một IP, nhiều A/AAAA records hoặc một VIP**, tùy nền tảng. **resolve không phải active health check, không cân bằng theo CPU và không đồng bộ session**.
- **Zone dùng chung giữa worker của một Nginx instance**, không tự chia sẻ qua các pod/VM. DNS động cũng không live-migrate connection WebSocket/gRPC hoặc response streaming đang mở.
- Khi kiểm thử, hãy **đổi bản ghi trong lab mà không reload**, so sánh hostname tĩnh với nhóm có resolve, kiểm tra **$upstream_addr** và truy vấn tới đúng DNS resolver.
- Bảo vệ DNS và danh sách backend tin cậy; nếu proxy HTTPS upstream, xác minh CA, SNI và tên chứng chỉ theo hostname dịch vụ.

### Tài liệu chính thức để đối chiếu khi triển khai

- Nginx HTTP upstream module — các chỉ thị **server resolve**, **zone**, **resolver**, **resolver_timeout**: https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- Nginx HTTP core module — ngữ cảnh và cơ chế **resolver**, **valid**: https://nginx.org/en/docs/http/ngx_http_core_module.html
- Thông báo phát hành **nginx 1.27.3**, ngày **26/11/2024**: https://mailman.nginx.org/pipermail/nginx/2024-November/CNNV5ATLBFSCBAHGQGTLPPAKBQAQJ7K3.html

Tài liệu tính năng có thể tiếp tục thay đổi theo các phiên bản mới. Khi áp dụng thực tế, đối chiếu trang tài liệu của **binary và edition đang chạy**, không lấy một ví dụ trên Internet làm bằng chứng tất cả môi trường đều hỗ trợ.
