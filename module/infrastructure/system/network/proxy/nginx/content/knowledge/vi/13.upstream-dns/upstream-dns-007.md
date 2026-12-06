# Tên DNS nhiều địa chỉ, IPv4, IPv6 và tác động đến kết nối

## 1. Đặt vấn đề: một tên backend không nhất thiết tương ứng một máy

Trong chương **DNS của upstream** của module **NETWORK_PROXY_NGINX**, Nginx được triển khai làm web server và reverse proxy đứng trước backend. Người vận hành thiết lập `virtual host`, `location`, nhóm `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập, logging và xử lý lỗi. Một chi tiết thường bị đánh giá thấp là **cách Nginx biến tên DNS của upstream thành các địa chỉ IP để kết nối**.

Giả sử backend được khai báo bằng tên:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}
```

Tên `api.internal.example.test` có thể có **nhiều bản ghi A**, **nhiều bản ghi AAAA**, hoặc cả hai:

```text
api.internal.example.test.  A     192.0.2.11
api.internal.example.test.  A     192.0.2.12
api.internal.example.test.  AAAA  2001:db8::11
api.internal.example.test.  AAAA  2001:db8::12
```

Các dải `192.0.2.0/24` và `2001:db8::/32` trong ví dụ là địa chỉ **dành cho tài liệu**, không phải những server truy cập được trên Internet.

Một tên DNS với bốn địa chỉ **không có nghĩa có một đường kết nối duy nhất**. Nginx có thể tạo nhiều peer từ những địa chỉ được phân giải, lựa chọn peer theo thuật toán cân bằng tải, gặp lỗi với một họ IP nhưng thành công với họ còn lại, hoặc vẫn sử dụng tập IP cũ sau khi bản ghi DNS đã đổi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bản ghi `A` (IPv4), `AAAA` (IPv6), địa chỉ kết nối thực tế và tên host ứng dụng.
2. Giải thích khi nào tên DNS được phân giải **lúc nạp cấu hình** và khi nào có thể được **cập nhật động** trong Nginx.
3. Hiểu ý nghĩa của nhiều địa chỉ trong một tên DNS đối với cân bằng tải, retry, timeout và phát hiện peer lỗi.
4. Sử dụng đúng cú pháp IPv6 literal trong `upstream` hoặc `proxy_pass`.
5. Cấu hình `resolver` và `resolve` khi phiên bản/build hỗ trợ, phân biệt chúng với DNS resolver của hệ điều hành.
6. Chẩn đoán trường hợp IPv6 không có tuyến, DNS đổi IP nhưng request vẫn tới IP cũ, hoặc HTTPS upstream lỗi do Host/SNI.
7. Thực hành kiểm chứng bằng `dig`/`getent`, `nginx -t`, `curl` và log `$upstream_addr`.

> **Phạm vi:** Các ví dụ dành cho HTTP proxy với `proxy_pass`. Hành vi cụ thể của tùy chọn cập nhật DNS động phụ thuộc **phiên bản và bản build Nginx**; trước khi dùng ở production hãy kiểm tra tài liệu và khả năng của chính binary đang chạy.

## 2. DNS trả tên và địa chỉ, không trả trạng thái khỏe của backend

Tên miền là định danh để hệ thống truy vấn thông tin DNS. Với kết nối TCP/HTTP thông thường, hai loại bản ghi quan trọng là:

| Bản ghi | Giá trị | Vai trò |
| --- | --- | --- |
| `A` | Địa chỉ IPv4, ví dụ `192.0.2.11` | Cho phép kết nối tới IPv4 |
| `AAAA` | Địa chỉ IPv6, ví dụ `2001:db8::11` | Cho phép kết nối tới IPv6 |
| `CNAME` | Alias tới tên khác | Quá trình phân giải có thể phải tiếp tục tới tên đích |
| `SRV` | Dịch vụ, port, priority/weight | Chỉ được dùng khi thành phần ứng dụng có logic hỗ trợ SRV; không mặc nhiên áp cho mọi `proxy_pass` |

Một tập DNS trả về có thể chứa nhiều IP cho một tên. Việc một bản ghi tồn tại **không chứng minh**:

- Ứng dụng ở IP đó đã khởi động.
- Port backend đang lắng nghe hoặc firewall cho phép kết nối.
- Máy có tuyến IPv6 đến địa chỉ AAAA.
- TLS handshake thành công hoặc certificate hợp lệ.
- Backend trả đúng phiên bản ứng dụng và đáp ứng endpoint được yêu cầu.
- IP mới đang nhận traffic từ Nginx ở thời điểm bạn kiểm tra DNS.

**DNS discovery** (tìm địa chỉ) và **health checking** (đánh giá có dùng được peer hay không) là hai chức năng riêng. Với Nginx, `max_fails`/`fail_timeout` hoặc health check ở tầng điều phối có thể bổ sung cho DNS, nhưng không biến câu trả lời DNS thành bằng chứng backend khỏe.

### 2.1. Đường đi từ client đến backend

```mermaid
flowchart LR
    C["Client: https://api.example.test"] --> N["Nginx reverse proxy"]
    N --> D["Phân giải tên upstream"]
    D --> A["A: IPv4-1, IPv4-2"]
    D --> B["AAAA: IPv6-1, IPv6-2"]
    A --> P["Lựa chọn peer, kết nối TCP/TLS"]
    B --> P
    P --> U["Backend"]
```

**Không đồng nhất DNS của phía client với DNS của phía Nginx.** Client có thể dùng DNS để tìm **Nginx public**, còn Nginx dùng DNS riêng để tìm **backend internal**. Đây là hai bước phân giải khác nhau, có thể dùng máy chủ DNS, TTL, cache và chính sách IPv4/IPv6 khác nhau.

## 3. Khi một tên có nhiều địa chỉ, Nginx chọn peer thế nào?

Với một tên được phân giải tĩnh lúc nạp cấu hình, Nginx HTTP upstream có thể sử dụng **các địa chỉ nhận được như những peer**. Thuật toán mặc định của nhóm upstream là **round robin**, nếu không có cấu hình cân bằng tải khác.

Ví dụ:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

Nếu lần phân giải tên cho Nginx trả hai địa chỉ IPv4:

```text
api.internal.example.test → 192.0.2.11
                          → 192.0.2.12
```

thì request có thể được gửi tới **cả hai địa chỉ**. Trong tình huống có nhiều bản ghi AAAA và hệ thống/Nginx dùng IPv6, các địa chỉ IPv6 cũng có thể tham gia tập peer.

Không suy từ “một dòng `server hostname:port;`” rằng chỉ có **một kết nối đến một IP cố định**. Trái lại, cũng không kết luận “một tên có bốn IP thì mỗi IP chắc chắn nhận đúng 25% request”. Phân bố thực tế còn phụ thuộc thuật toán, lỗi peer, kết nối đã tồn tại, các địa chỉ đã phân giải, worker, trọng số và tải thực tế.

### 3.1. Phân biệt DNS round robin với Nginx round robin

**DNS round robin** thường nói về việc DNS server thay đổi/thứ tự trả nhiều record A/AAAA giữa các lần hỏi. **Nginx round robin** là cách Nginx chọn peer trong tập địa chỉ mà nó đã biết.

Hai cơ chế không giống nhau:

| Vấn đề | DNS quyết định | Nginx quyết định |
| --- | --- | --- |
| Những bản ghi nào có trong câu trả lời? | Có | Không |
| Thứ tự và TTL record trong response? | Có | Nginx có thể dùng/cached theo cách riêng |
| Peer nào được chọn cho một HTTP request? | Không trực tiếp | Có |
| Có retry sang peer khác khi lỗi? | Không | Theo chính sách proxy/upstream |
| Có tạm tránh peer đang lỗi? | Không trực tiếp | Theo trạng thái/passive health và cấu hình |
| Có cập nhật khi record DNS đổi? | DNS trả dữ liệu mới cho truy vấn mới | Chỉ khi Nginx thực hiện phân giải lại bằng cơ chế thích hợp |

DNS trả nhiều IP **không thay thế** sự giám sát, retry, kiểm tra readiness và quản lý capacity của backend.

### 3.2. Nhiều IP không phải lúc nào cũng nhiều instance độc lập

Một vài cấu trúc DNS có thể dẫn tới các IP khác nhau của **cùng một dịch vụ cân bằng tải** (VIP, anycast, LB), hoặc một tập IP thuộc các node khác nhau. Với mỗi IP, Nginx chỉ thấy **điểm kết nối**. Nó không tự biết hai IP thuộc cùng một máy hay khác khu vực lỗi.

Vì vậy, khi đọc log `$upstream_addr`, hãy liên hệ với sơ đồ topology thực tế. Một tên trả ba IP không tự chứng minh có ba failure domain độc lập.

## 4. Hai thời điểm phân giải DNS dễ bị nhầm

Điểm cốt lõi không phải chỉ “DNS có TTL bao nhiêu”, mà là **Nginx dùng cơ chế tra cứu nào cho cấu hình đang chạy**.

### 4.1. Phân giải tĩnh khi đọc cấu hình

Ví dụ:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

Ở dạng thông dụng **không dùng `resolve`**, tên upstream được phân giải **khi Nginx nạp cấu hình** (khởi động hoặc reload). Các IP được phát hiện lúc này có thể tiếp tục được sử dụng trong vòng đời cấu hình đang hiệu lực, ngay cả khi DNS sau đó đổi.

Ví dụ:

```text
09:00  DNS: api.internal → 10.10.1.11, 10.10.1.12
09:01  Nginx start/reload → ghi nhận tập IP hiện tại
09:10  DNS đổi thành → 10.10.2.21, 10.10.2.22
09:15  Nginx chưa reload → vẫn có thể thử các IP cũ
09:20  Nginx reload → phân giải lại tên theo cấu hình tĩnh
```

Đây là vấn đề quan trọng ở hạ tầng có pod/container thay IP, autoscaling, blue/green deployment hoặc dịch vụ sử dụng nhiều endpoint biến động.

**Không được suy ra rằng TTL 10 giây sẽ tự làm Nginx cập nhật địa chỉ trong mọi cấu hình.** TTL có ý nghĩa khi component thực hiện truy vấn lại; nếu cấu hình chỉ phân giải lúc nạp, việc bản ghi DNS đã hết TTL không buộc worker hiện tại tự tìm IP mới.

### 4.2. Phân giải trong thời gian chạy

Có những cách cấu hình Nginx hỗ trợ tra cứu tên DNS sau khi đã chạy:

- Dùng `resolver` với hostname được đánh giá qua **biến** trong `proxy_pass` (cần hiểu hệ quả về URI và tên upstream).
- Dùng tham số `resolve` ở `upstream server` với shared memory `zone` và DNS `resolver`, **trên phiên bản/build Nginx có hỗ trợ**.

Hai cách này có quy tắc và chi phí khác nhau. Không coi việc chỉ khai báo `resolver` đâu đó trong `http` là đủ để **mọi** tên backend tĩnh tự cập nhật.

### 4.3. Bảng quyết định nhanh

| Kiểu khai báo | Thời điểm/điều kiện DNS điển hình | Có tự theo dõi thay đổi DNS? |
| --- | --- | --- |
| `server api.internal.example.test:9000;` không có `resolve` | Lúc nạp cấu hình upstream | Không theo TTL trong cấu hình tĩnh thông thường |
| `proxy_pass http://api.internal.example.test:9000;` không có biến | Thường khi nạp cấu hình | Không mặc nhiên cập nhật động |
| `proxy_pass http://$backend_name;` với `resolver` | Trong runtime, dùng resolver của Nginx khi tên cần phân giải | Có thể tra cứu lại theo cache/TTL |
| `server api.internal.example.test:9000 resolve;` trong upstream có `zone` và `resolver` | Runtime theo cơ chế `resolve` được hỗ trợ | Có, theo cơ chế DNS resolver Nginx |
| Backend IP literal | Không cần DNS cho IP literal | Không có tên DNS để theo dõi |

Khi khởi động với tên tĩnh không thể phân giải, Nginx có thể báo lỗi dạng `host not found in upstream` và **không chấp nhận cấu hình**. Với cơ chế runtime DNS, biểu hiện lỗi và xử lý khi không tìm được record có thể khác, cần xem error log thực tế.

## 5. A, AAAA và việc lựa chọn IPv4/IPv6

IPv4 và IPv6 là hai họ địa chỉ mạng khác nhau. Khi DNS có cả A và AAAA, một máy có thể kết nối IPv4 được nhưng không có IPv6 route hoặc backend IPv6 không lắng nghe cổng tương ứng.

```text
DNS api.internal.example.test
    A     10.10.1.11        --> IPv4 TCP:9000 (khỏe)
    AAAA  2001:db8::11     --> IPv6 TCP:9000 (không có route trong lab)
```

Nếu Nginx biết cả hai địa chỉ và thử IPv6 không khả dụng, có thể ghi nhận lỗi kết nối như `Network is unreachable`, `Connection refused` hoặc timeout tùy môi trường. Nginx có thể thử peer khác **nếu chính sách và điều kiện retry cho phép**, nhưng đừng mặc định nó luôn thực hiện “Happy Eyeballs” giống một số trình duyệt.

### 5.1. Thực tế khác nhau giữa các môi trường

- Trong **Linux container**, host có IPv6 có thể hoạt động nhưng network namespace/container lại không được cấp route IPv6.
- Trong **Kubernetes**, cấu hình single-stack IPv4, single-stack IPv6 hoặc dual-stack ảnh hưởng địa chỉ mà backend có thể nhận; không suy từ DNS bên ngoài rằng pod có route.
- Trong **VM có firewall**, cổng 9000 có thể mở IPv4 nhưng bị chặn với IPv6.
- Trong **on-prem**, AAAA có thể trỏ đến IP đã ngừng hoạt động trong khi A vẫn đúng.
- Với **TLS upstream**, TCP IPv6 thành công chưa chứng minh chứng chỉ, SNI hoặc HTTP Host đúng.

Mỗi họ địa chỉ cần được kiểm tra **kết nối thật**, không chỉ kiểm tra record DNS có tồn tại.

### 5.2. Cú pháp IPv6 literal cần dấu ngoặc vuông

Địa chỉ IPv6 có dấu `:` vốn là ký tự phân cách giữa host và port. Khi viết literal IPv6 trong URL hoặc tham số `server`, hãy đặt IP trong dấu `[ ]`:

```nginx
upstream api_pool {
    server [2001:db8::11]:9000;
    server [2001:db8::12]:9000;
}
```

Với proxy_pass:

```nginx
location /demo/ {
    proxy_pass http://[2001:db8::11]:9000;
}
```

Địa chỉ `2001:db8::11` chỉ là ví dụ minh họa. Trong lab trên máy có IPv6 loopback:

```nginx
upstream ipv6_local {
    server [::1]:19001;
}
```

Không viết `2001:db8::11:9000` rồi mong Nginx tự xác định phần nào là port. Đối với URL client, literal IPv6 cũng cần ngoặc:

```bash
curl -g -6 -i 'http://[::1]:19001/'
```

Lệnh chỉ chạy được nếu có HTTP server lắng nghe ở `[::1]:19001`. `-6` buộc curl dùng IPv6 cho kết nối của chính curl, **không buộc Nginx dùng IPv6 khi chọn upstream** nếu curl đang gọi một Nginx proxy.

## 6. Cấu hình resolver và DNS TTL trong Nginx

### 6.1. `resolver` làm gì?

`resolver` cho Nginx biết **DNS server nào sẽ trả lời các truy vấn runtime** của Nginx trong những trường hợp module cần nó. Ví dụ:

```nginx
http {
    resolver 10.96.0.10 valid=30s;
    resolver_timeout 5s;

    # Các server/upstream/location được đặt ở đây.
}
```

Địa chỉ `10.96.0.10` thường gặp trong ví dụ cụm Kubernetes nhưng **không phải IP DNS chuẩn của mọi cluster**. Phải lấy IP DNS thật từ môi trường đang chạy, có tuyến và firewall tương ứng.

- `resolver <IP>;`: chỉ định DNS nameserver mà Nginx dùng khi thực hiện tra cứu runtime.
- `valid=30s`: điều chỉnh thời gian cache tính hợp lệ của câu trả lời DNS trong Nginx thay vì dựa nguyên vào TTL.
- `resolver_timeout 5s;`: giới hạn thời gian chờ cho việc phân giải DNS ở những trường hợp dùng resolver.

**Điểm dễ nhầm:** DNS resolver nội bộ của Nginx không nhất thiết dùng đúng cấu hình `/etc/resolv.conf`/`/etc/hosts` mà bạn kiểm tra bằng `getent`. Các phép thử DNS hệ điều hành và phép thử DNS runtime của Nginx có thể quan sát kết quả khác nhau.

### 6.2. Chọn IPv4 hoặc IPv6 cho tra cứu runtime

Trong các phiên bản hỗ trợ các tùy chọn tương ứng:

```nginx
# Chỉ tìm A, không truy vấn AAAA qua resolver Nginx.
resolver 10.96.0.10 valid=30s ipv6=off;

# Chỉ tìm AAAA, không truy vấn A: cần kiểm tra hỗ trợ phiên bản.
# resolver 10.96.0.10 valid=30s ipv4=off;
```

`ipv6=off` hữu ích khi mạng Nginx **chỉ hỗ trợ IPv4**, tránh thử các địa chỉ IPv6 do resolver của Nginx trả về. `ipv4=off` dùng cho trường hợp IPv6-only khi phiên bản Nginx có hỗ trợ.

Đừng hiểu đây là cách “tắt IPv6 trên toàn hệ điều hành” hay thay đổi tất cả quá trình phân giải tên tĩnh. Chúng là **tùy chọn của resolver Nginx ở những đường code sử dụng nó**. Đối với tên được phân giải bằng cơ chế startup qua hệ điều hành, cần kiểm tra độc lập.

### 6.3. TTL và thời gian hội tụ

Giả sử DNS có TTL 60 giây, nhưng Nginx cấu hình `valid=10s` trong resolver runtime. Nginx có thể kiểm tra lại tên theo thời gian cache được cấu hình; không có lời hứa mọi request đúng tại giây thứ 10 đều sẽ có địa chỉ mới.

Có thể bị ảnh hưởng bởi:

- DNS authoritative và cache trung gian.
- Nginx resolver cache.
- Việc peer đang có kết nối keepalive.
- Trạng thái retry/passive health.
- Nhiều worker, upstream shared zone và số replica.
- Thời điểm các truy vấn/response DNS thực sự hoàn tất.

**TTL nhỏ không bảo đảm zero downtime.** Nếu record DNS cập nhật trước khi backend cũ ngừng nhận traffic, hãy bảo đảm cả hai thế hệ backend còn hoạt động trong khoảng hội tụ phù hợp.

## 7. Cập nhật địa chỉ động bằng `server ... resolve`

Trên **những phiên bản Nginx có hỗ trợ** tham số `resolve` ở upstream HTTP (trong Nginx Open Source, khả năng này được mở rộng từ dòng phiên bản 1.27.3; ở các phiên bản cũ cần kiểm tra loại bản phát hành và tính năng), có thể cấu hình như sau:

```nginx
http {
    # Phải thay IP bằng DNS server có thật trong môi trường.
    resolver 10.96.0.10 valid=20s;
    resolver_timeout 5s;

    upstream api_pool {
        # Shared memory zone cần cho các cập nhật peer động.
        zone api_pool 64k;

        # Theo dõi địa chỉ A/AAAA của tên.
        server api.internal.example.test:9000 resolve;

        # Một peer khác hoặc nhóm khác có thể được thêm khi cần.
    }

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Cần hiểu từng phần:

1. `resolver` chỉ định DNS server sẽ được Nginx hỏi **trong thời gian chạy**.
2. `zone api_pool 64k;` dành vùng bộ nhớ chia sẻ cho nhóm upstream; việc cập nhật danh sách peer cần vùng này trong cơ chế `resolve` tương ứng.
3. `server ... resolve;` cho Nginx biết phải theo dõi các thay đổi địa chỉ của tên này.
4. Tên có thể đổi từ một A sang nhiều A, từ A sang AAAA hoặc thay tập địa chỉ theo DNS. Nginx cập nhật peer theo cơ chế và thời điểm resolver của nó.
5. Phần request HTTP vẫn dùng `proxy_pass http://api_pool;` trỏ vào **upstream group**, không phụ thuộc ứng dụng client biết từng IP backend.

**Không dùng một cấu hình dynamic chỉ vì nó không bị lỗi cú pháp trên một máy khác.** Kiểm tra bản Nginx thực tế, module, vùng nhớ, resolver hoạt động, phản hồi DNS khi scale và behavior khi DNS không có bản ghi hợp lệ.

### 7.1. Nếu phiên bản không hỗ trợ `resolve`

Với bản không hỗ trợ tham số này, `nginx -t` có thể báo tham số không hợp lệ. Những lựa chọn thường gặp:

- Dùng upstream tĩnh và **reload có kiểm soát** khi tập endpoint thay đổi.
- Dùng `proxy_pass` chứa hostname qua biến cùng `resolver` để có phân giải runtime, nhưng phải kiểm soát URI, Host, DNS/cache và quan sát kỹ.
- Dùng controller/LB/service discovery bên ngoài quản lý endpoint, phát lại cấu hình Nginx phù hợp phiên bản.
- Cập nhật Nginx theo quy trình quản lý phiên bản nếu giải pháp cần capability mới.

Không lặng lẽ chuyển sang một cơ chế mới mà chưa xem tác động bảo mật và vận hành.

### 7.2. `resolver` không tự làm upstream tĩnh cập nhật

Cấu hình:

```nginx
http {
    resolver 10.96.0.10 valid=10s;

    upstream api_pool {
        server api.internal.example.test:9000;
    }
}
```

**Không có `resolve`** ở dòng `server`. Đừng kết luận rằng mọi 10 giây Nginx sẽ tự làm mới IP của peer chỉ vì khai báo `resolver`. Trong trường hợp upstream tĩnh thông thường, IP được dùng sau nạp cấu hình cho tới lần tải lại thích hợp.

## 8. Phân giải runtime bằng hostname trong `proxy_pass` có biến

Một mẫu khác sử dụng biến làm tên backend đích. Ví dụ:

```nginx
http {
    resolver 10.96.0.10 valid=20s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            # Backend cố định do operator cấu hình, không lấy từ client.
            set $backend_name api.internal.example.test;

            proxy_set_header Host api.internal.example.test;
            proxy_pass http://$backend_name:9000;
        }
    }
}
```

Khi đích trong `proxy_pass` được xây dựng bằng biến và tên phải được phân giải trong runtime, Nginx sử dụng resolver phù hợp; điều này **không đồng nghĩa** mọi request nhất thiết phát một DNS query, vì có caching.

### 8.1. Khác biệt quan trọng về đường dẫn

Quy tắc thay thế URI của `proxy_pass` **có/không chứa thành phần URI** khác nhau, và khi có biến còn có những quy tắc riêng. Ví dụ:

```nginx
location /api/ {
    set $backend_name api.internal.example.test;

    # Dạng không đưa URI thay thế: cần kiểm chứng request-target backend.
    proxy_pass http://$backend_name:9000;
}
```

Không tự ý đổi thành:

```nginx
location /api/ {
    set $backend_name api.internal.example.test;

    # CẢNH BÁO: với biến trong proxy_pass, / có thể được gửi
    # như URI chỉ định thay vì thay prefix như cách cấu hình tĩnh.
    proxy_pass http://$backend_name:9000/;
}
```

Hãy dùng backend echo ghi lại request path và query để kiểm chứng chính xác. Không coi việc thêm dấu slash cuối là thay đổi vô hại, đặc biệt với API có chữ ký URL hoặc routing phân cấp.

### 8.2. Đừng nhận hostname upstream từ tham số client

Đây là kiểu cấu hình cần tránh:

```nginx
# KHÔNG DÙNG: client quyết định tên/đích kết nối của proxy.
location /fetch {
    proxy_pass http://$arg_target;
}
```

Khi client điều khiển host hoặc URL được resolve, họ có thể tìm cách khiến proxy kết nối đến dịch vụ nội bộ, metadata service, máy chủ ngoài hoặc địa chỉ nhạy cảm — rủi ro **SSRF**. Việc dùng DNS hoặc lọc chuỗi đơn giản không biến giá trị `$arg_target` thành nguồn tin cậy; còn có rủi ro DNS rebinding và thay đổi IP qua thời gian.

Một thiết kế an toàn hơn là **tập backend do operator quản lý**, không lấy tên miền tùy ý từ client. Nếu bắt buộc có redirect/proxy động, cần phân tích URL, giới hạn origin, IP đích, giao thức, DNS kết quả, chống chuyển sang địa chỉ private/loopback không được phép, kiểm soát network egress và xác minh lại trên từng kết nối theo hợp đồng bảo mật.

## 9. IPv4/IPv6 và việc thử lại kết nối

Giả sử upstream group sau phân giải có hai peer:

```text
api.internal.example.test:9000
  ├─ A    10.10.1.11:9000    hoạt động
  └─ AAAA [2001:db8::11]:9000   không có IPv6 route
```

Nginx có thể chọn peer IPv6 và gặp lỗi kết nối, ví dụ:

```text
connect() failed (101: Network is unreachable) while connecting to upstream
```

Dòng log mang tính minh họa; mã hệ điều hành và câu chữ chính xác phụ thuộc nền tảng.

Một cấu hình retry HTTP đơn giản:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;

        proxy_next_upstream error timeout;
        proxy_next_upstream_tries 2;
    }
}
```

Ý nghĩa:

- Nếu một peer lỗi ở pha kết nối/giao tiếp phù hợp, Nginx có thể thử **peer khác**.
- `proxy_next_upstream_tries 2` giới hạn số lần thử upstream của một request; không bảo đảm lần thử kế tiếp sẽ là IPv4.
- Khi không còn peer được phép hoặc thời gian/điều kiện retry không cho phép, client vẫn có thể nhận 502/504 hoặc lỗi khác.
- `proxy_connect_timeout` chỉ giới hạn thời gian thiết lập kết nối; không sửa được IPv6 route sai.
- Khi request đã gửi tác dụng phụ đến backend hoặc response đã truyền tới client, retry có giới hạn an toàn riêng.

**Không dùng retry để che mãi một bản ghi AAAA không sử dụng được.** Mỗi lần thử lỗi có thể làm tăng latency và gây 5xx khi các peer khác cũng bị quá tải. Tốt nhất là điều chỉnh DNS để chỉ quảng bá các endpoint reachable, sửa tuyến IPv6 hoặc cấu hình resolver runtime giới hạn họ IP khi kiến trúc cần.

### 9.1. Ảnh hưởng của passive health checking

Nếu các địa chỉ được Nginx coi là các peer trong upstream group, trạng thái thất bại có thể tác động đến việc Nginx tiếp tục chọn từng peer theo `max_fails`/`fail_timeout`. Nhưng:

- Cơ chế này dựa trên các **lần giao tiếp đã thất bại**, không thay thế đo reachability trước khi đưa IP vào DNS.
- Khi hết `fail_timeout`, peer có thể được thử lại; Nginx không tự biết route IPv6 đã được sửa.
- Với các nhóm có nhiều worker/replica, trạng thái peer có thể khác nhau tùy cách chia sẻ và điều phối.
- Một tên DNS chứa nhiều IP không miễn trừ việc thiết kế readiness và giảm tải.

Với API POST có tác dụng phụ, đừng mở rộng `proxy_next_upstream non_idempotent` chỉ để hy vọng thử qua IPv4 sau lỗi IPv6: có nguy cơ xử lý trùng nếu request đã đến backend. Dùng idempotency key/transaction khi nghiệp vụ thực sự cần retry.

### 9.2. Không dựa vào hành vi Happy Eyeballs của trình duyệt

Nhiều thư viện client hiện đại có cơ chế cạnh tranh/từng bước thử kết nối IPv4/IPv6 để giảm độ trễ khi một họ IP hỏng. **Không mặc định** Nginx HTTP proxy sẽ có cùng thuật toán với trình duyệt ở mỗi request. Hãy đo đường kết nối thực tế qua `$upstream_addr` và `$upstream_connect_time`.

## 10. HTTPS tới upstream: Host, SNI và địa chỉ TCP là ba thứ khác nhau

Khi Nginx dùng `proxy_pass https://...`, có ít nhất ba danh tính cần phân biệt:

1. **IP/port kết nối TCP:** được chọn sau phân giải DNS hoặc từ IP literal.
2. **HTTP Host header:** giá trị backend dùng để chọn virtual host/routing, có thể được Nginx đặt bằng `proxy_set_header`.
3. **Tên SNI/TLS và tên xác minh chứng chỉ:** dùng trong TLS handshake và kiểm tra certificate.

Ví dụ:

```nginx
upstream secure_api {
    server api.internal.example.test:9443;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass https://secure_api;

        # HTTP authority mà backend cần nhận.
        proxy_set_header Host api.internal.example.test;

        # Bật SNI cho kết nối TLS tới upstream.
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example.test;

        # Cần một trust store phù hợp do tổ chức quản lý.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
```

Ở ví dụ này, `secure_api` là **tên nhóm upstream**, còn certificate được kỳ vọng cho `api.internal.example.test`. Nếu không đặt đúng `proxy_ssl_name` và chính sách TLS, Nginx có thể dùng tên không như bạn dự kiến khi proxy tới nhóm, khiến SNI/certificate verification thất bại.

**Không giải quyết lỗi TLS bằng cách tắt xác minh chứng chỉ** (`proxy_ssl_verify off`) trong production. Hãy kiểm tra CA, tên trong SAN, SNI, TLS phiên bản và certificate do từng địa chỉ A/AAAA phục vụ.

### 10.1. Vì sao một IP lỗi TLS trong khi IP khác bình thường?

DNS có thể trả nhiều IP thuộc các bản deploy khác nhau. Một backend cũ có chứng chỉ thiếu SAN, backend khác có SNI route sai; vì vậy cùng một hostname có thể có **tỷ lệ lỗi TLS không ổn định theo peer**.

Kiểm tra:

- Backend qua từng IP với **đúng tên SNI**.
- Các chứng chỉ/chuỗi CA triển khai trên tất cả peer.
- HTTP Host thật backend thấy.
- `$upstream_addr` và error log chứa chi tiết TLS handshake.
- Việc certificate rotation hoặc DNS cutover có đồng bộ giữa các node không.

Dùng `openssl s_client -connect ... -servername ...` hoặc công cụ HTTPS phù hợp trong môi trường thử được phép; không kết luận chứng chỉ đúng chỉ từ việc kết nối TCP thành công.

## 11. Quan sát DNS bằng dig, getent và kiểm thử kết nối

### 11.1. Tra cứu A/AAAA độc lập

Trên máy có các công cụ DNS:

```bash
dig +short A api.internal.example.test
dig +short AAAA api.internal.example.test

# Tra qua DNS server cụ thể mà Nginx runtime dự kiến dùng.
dig @10.96.0.10 +noall +answer api.internal.example.test A
dig @10.96.0.10 +noall +answer api.internal.example.test AAAA

# Tra theo cơ chế name service của hệ điều hành/glibc (nếu có).
getent ahostsv4 api.internal.example.test
getent ahostsv6 api.internal.example.test
```

Lưu ý: địa chỉ DNS `10.96.0.10` là ví dụ, phải thay bằng resolver thật. Kết quả `getent` có thể dựa trên `/etc/hosts` và cấu hình NSS của OS, không nhất thiết giống truy vấn DNS mạng bằng `dig`. Một DNS trả cả A và AAAA cũng chưa chắc Nginx đã dùng cả hai trong cấu hình cụ thể.

**Các lệnh này quan sát hệ thống DNS ở thời điểm chạy lệnh, không chứng minh Nginx đang kết nối IP nào.** Muốn biết IP thực tế mà Nginx đã dùng, cần log upstream hoặc quan sát kết nối.

### 11.2. Đo kết nối theo từng họ IP

Nếu bạn có quyền truy cập backend trực tiếp, so sánh client curl trên cùng host/network namespace với Nginx:

```bash
# Ép curl chọn IPv4 khi gọi backend theo hostname.
curl -4 -sS -i --connect-timeout 3 \
  'http://api.internal.example.test:9000/health'

# Ép curl chọn IPv6; chỉ thành công nếu DNS, route và backend hỗ trợ.
curl -6 -sS -i --connect-timeout 3 \
  'http://api.internal.example.test:9000/health'
```

Đây là thử nghiệm **phía curl**. Nó không ép Nginx chọn cùng họ IP khi bạn gọi Nginx bằng IPv4. Với HTTPS và nhiều IP, có thể dùng `--resolve` để ánh xạ **hostname/port** của URL tới một IP cụ thể mà vẫn giữ hostname/SNI:

```bash
# Mẫu thử IPv4; thay bằng IP reachable trong môi trường.
curl -i --resolve api.internal.example.test:9443:10.10.1.11 \
  'https://api.internal.example.test:9443/health'

# Mẫu thử IPv6; cú pháp IPv6 dùng dấu ngoặc vuông.
curl -i --resolve 'api.internal.example.test:9443:[2001:db8::11]' \
  'https://api.internal.example.test:9443/health'
```

Chỉ nên kiểm thử những đích mình sở hữu/được phép truy cập. `--resolve` ở curl **không** thay đổi DNS mà Nginx đang sử dụng.

### 11.3. Kiểm tra route và socket

Một số lệnh chẩn đoán Linux có ích:

```bash
# Kiểm tra địa chỉ IPv4/IPv6 và route của namespace đang chạy.
ip -4 addr
ip -6 addr
ip -4 route
ip -6 route

# Kiểm tra kết nối TCP tới upstream khi có traffic.
ss -tn
```

Nếu Nginx chạy trong container/Kubernetes pod, các lệnh cần được thực hiện **trong namespace hoặc container phù hợp**. Chạy trên host thay vì trong pod có thể cho kết quả khác.

## 12. Log Nginx: bằng chứng peer nào thực sự được chọn

Cấu hình log ví dụ trong `http`:

```nginx
log_format upstream_dns
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/upstream-dns.log upstream_dns;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

Các biến cần đọc:

| Biến | Cho biết điều gì |
| --- | --- |
| `$upstream_addr` | Địa chỉ IP:port backend mà Nginx thực sự thử, có thể nhiều giá trị khi retry |
| `$upstream_status` | Status của các lần tương tác upstream, khi có |
| `$upstream_connect_time` | Thời gian kết nối tới từng lần upstream theo đo lường Nginx |
| `$upstream_response_time` | Thời gian tương tác backend |
| `$status` | Mã HTTP cuối cùng client nhận |
| `$request_time` | Thời gian xử lý phía Nginx cho request |
| `$request_id` | ID hỗ trợ đối chiếu log trong nhiều chặng nếu được truyền đúng |

Ví dụ minh họa:

```text
status=200 upstream_addr="10.10.1.11:9000" upstream_status="200"
status=200 upstream_addr="[2001:db8::11]:9000, 10.10.1.11:9000" upstream_status="502, 200"
```

Một request có thể trả **200** tới client sau khi Nginx đã gặp lỗi ở IPv6 rồi retry thành công qua IPv4. Vì vậy, chỉ nhìn biểu đồ 5xx client có thể bỏ sót lỗi connect lặp lại ở một địa chỉ do DNS quảng bá.

Trong log thực tế, cách hiển thị `$upstream_status` cho lỗi kết nối có thể khác ví dụ. Đối chiếu error log, không suy rằng chắc chắn backend đã tự trả status HTTP 502.

### 12.1. Thử lại sau khi DNS đổi

Quy trình quan sát cần có mốc trước/sau:

1. Lưu tập bản ghi A/AAAA và TTL tại thời điểm `T0`.
2. Ghi phiên bản/config Nginx đang sử dụng: tĩnh hay runtime `resolve`.
3. Gửi các request giống nhau trong khoảng xác định, ghi `$upstream_addr`.
4. Thay đổi bản ghi trong **DNS lab có quyền quản lý**.
5. Chờ theo TTL/cache/`valid` phù hợp hoặc reload nếu dùng phân giải tĩnh.
6. Gửi lại request và so sánh IP xuất hiện trong log, error rate và latency.

Đừng dùng “`dig` đã thấy IP mới” làm kết luận Nginx chắc chắn đang dùng IP mới. **`$upstream_addr` mới là bằng chứng trực tiếp hơn về peer được thử.**

**Lưu ý riêng tư:** log request và query có thể chứa token, session hoặc signed URL. Không ghi quá nhiều header/cookie vào log chung; đặt retention, quyền xem và masking phù hợp.

## 13. Lab: tên local ánh xạ nhiều IPv4 và hành vi reload

Lab này minh họa **phân giải tĩnh** bằng tên có nhiều địa chỉ và sự thay đổi sau reload. Nó không tự triển khai một DNS server; để phân giải local, ta sử dụng file hosts của **máy lab**. Vì `/etc/hosts` không tương đương DNS network resolver của Nginx, lab này **không chứng minh cơ chế runtime `resolve`** ở phần 7.

### 13.1. Điều kiện môi trường

- Linux có Nginx, Python 3 và `curl`.
- Dải loopback `127.0.0.0/8` hoạt động, ví dụ có thể bind `127.0.0.2`.
- Bạn được phép sửa `/etc/hosts` trong **máy lab**, không phải máy sản xuất.
- Các cổng 18080 và 19001 chưa bị dịch vụ khác sử dụng.
- Nếu môi trường chỉ route tới `127.0.0.1`, thay bằng hai IP loopback/địa chỉ lab reachable tương ứng.

### 13.2. Hai backend trên hai địa chỉ, cùng port

Tạo thư mục nội dung:

```bash
mkdir -p /tmp/nginx-dns-backend-a /tmp/nginx-dns-backend-b
printf 'backend-a-ipv4\n' > /tmp/nginx-dns-backend-a/index.html
printf 'backend-b-ipv4\n' > /tmp/nginx-dns-backend-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-dns-backend-a
python3 -m http.server 19001 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-dns-backend-b
python3 -m http.server 19001 --bind 127.0.0.2
```

Kiểm tra trực tiếp:

```bash
curl -sS http://127.0.0.1:19001/
curl -sS http://127.0.0.2:19001/
```

Kỳ vọng lần lượt là `backend-a-ipv4` và `backend-b-ipv4`. Nếu `127.0.0.2` không reachable trong môi trường lab, sửa topology trước; không dùng IP/tên của hệ thống không do bạn quản lý.

### 13.3. Khai báo tên ánh xạ tới hai địa chỉ

Trong **máy lab**, bổ sung những mục tương đương vào `/etc/hosts` theo cách được môi trường cho phép:

```text
127.0.0.1 backend.lab.test
127.0.0.2 backend.lab.test
```

Đảm bảo chưa có bản ghi cũ/mâu thuẫn cho tên đó. Kiểm tra:

```bash
getent ahostsv4 backend.lab.test
```

Nếu kết quả trả cả `127.0.0.1` và `127.0.0.2`, có thể tiếp tục. Tùy hệ điều hành/NSS, hành vi trả nhiều địa chỉ từ hosts khác nhau; nếu chỉ xuất hiện một IP, lab không đủ điều kiện chứng minh phân phối nhiều peer. Cần dùng DNS lab thực sự hoặc một hệ thống có tên được phân giải đa địa chỉ.

### 13.4. Cấu hình Nginx riêng

Lưu nội dung sau thành `/tmp/nginx-dns-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-dns-lab.pid;
error_log /tmp/nginx-dns-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format dns_lab
        '"$request" status=$status upstream="$upstream_addr"';

    access_log /tmp/nginx-dns-lab-access.log dns_lab;

    upstream lab_pool {
        # Tên được phân giải lúc load config; không dùng resolve.
        server backend.lab.test:19001;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://lab_pool;
            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Đây là file cấu hình cấp `main` độc lập. **Không dán `events`/`http` vào giữa cấu hình production.** Dùng file PID/log riêng, bảo đảm không đụng cổng của Nginx hệ thống.

```bash
sudo nginx -t -c /tmp/nginx-dns-lab.conf
sudo nginx -c /tmp/nginx-dns-lab.conf
```

Gửi nhiều request:

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 30 /tmp/nginx-dns-lab-access.log
```

Nếu Nginx phân giải được cả hai IPv4 và cả hai backend khỏe, bạn thường sẽ thấy response của cả A và B, cùng IP tương ứng ở `upstream_addr`. Không lấy thứ tự round robin chính xác như một điều kiện cố định; quan sát log thực tế.

### 13.5. Thay địa chỉ và reload

Sau khi đã có baseline:

1. Thử thay đổi **một mục hosts trong lab**, hoặc bỏ một IP ra khỏi câu trả lời cho `backend.lab.test`.
2. Gửi request qua Nginx **trước reload**; tên đã thay trong hosts nhưng worker dùng cấu hình tĩnh có thể vẫn thử tập IP đã nạp trước đó.
3. Chạy:

```bash
sudo nginx -t -c /tmp/nginx-dns-lab.conf
sudo nginx -s reload -c /tmp/nginx-dns-lab.conf
```

4. Gửi request lại rồi xem `$upstream_addr`. Một tập IP khác sau reload là tín hiệu phù hợp với quá trình phân giải lại.
5. Khôi phục `/etc/hosts` về trạng thái ban đầu và dừng đúng tiến trình lab:

```bash
sudo nginx -s quit -c /tmp/nginx-dns-lab.conf
```

**Giới hạn:** sửa hosts không mô phỏng TTL DNS thật. Muốn thử runtime `server ... resolve;`, cần một DNS server lab có A/AAAA đổi theo thời gian, Nginx có `resolver` trỏ đúng DNS đó, phiên bản hỗ trợ và quan sát IP trong log.

### 13.6. Lab IPv6 bổ sung

Nếu máy hỗ trợ IPv6 loopback, bạn có thể chạy thêm backend thứ ba bind `::1` trên port riêng:

```bash
python3 -m http.server 19002 --bind ::1
curl -g -6 -i 'http://[::1]:19002/'
```

Sau đó thử upstream IPv6 literal:

```nginx
upstream ipv6_lab {
    server [::1]:19002;
}
```

Hãy xác minh kết nối thật; chỉ thấy record AAAA hoặc địa chỉ `::1` không đảm bảo mọi mạng/container production có IPv6 end-to-end.

## 14. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân cần điều tra | Cách xử lý |
| --- | --- | --- |
| `nginx -t` báo `host not found in upstream` | Tên tĩnh không phân giải được lúc nạp cấu hình | Kiểm tra DNS/NSS của môi trường Nginx, tên, vùng mạng, dùng thiết kế runtime nếu cần |
| `dig` thấy IP mới nhưng Nginx vẫn tới IP cũ | Tên đang được phân giải tĩnh; chưa reload | Xác định loại cấu hình, reload có kiểm soát hoặc dùng `resolve` hỗ trợ |
| Chỉ một trong các IP có traffic | Kết quả Nginx phân giải khác mong đợi, peer bị lỗi/down hoặc thuật toán chọn khác | So `getent`/DNS với `$upstream_addr`, log và trạng thái peer |
| IPv4 hoạt động, IPv6 lỗi | Không có route, firewall, backend không listen IPv6 hoặc AAAA sai | Kiểm tra trong namespace Nginx, `curl -6`, kết nối tới IP cụ thể |
| Lỗi 502 không ổn định, client đôi khi vẫn 200 | Retry qua peer khác sau lỗi DNS/IP/TCP | Log `$upstream_addr`, `$upstream_status` và error log |
| `resolver` đã khai báo nhưng upstream không cập nhật | Thiếu `resolve` hoặc cấu hình dùng phân giải tĩnh | Kiểm tra cách khai báo và khả năng của phiên bản Nginx |
| `server ... resolve;` bị từ chối | Binary/build chưa hỗ trợ tham số hoặc thiếu thành phần cần thiết | Kiểm tra phiên bản, tài liệu, `zone` và `resolver` |
| DNS runtime thường xuyên timeout | DNS IP sai, UDP/TCP 53 bị chặn, resolver quá tải, routing lỗi | Đo truy vấn từ môi trường Nginx, kiểm tra DNS server và `resolver_timeout` |
| HTTPS upstream chỉ lỗi ở một IP | SNI/SAN/CA không đồng nhất giữa backend IPv4/IPv6 | Đối chiếu certificate từng IP với cùng tên SNI |
| Backend nhận Host sai hoặc redirect về tên nội bộ | `Host` gửi upstream khác hostname public/đích dự kiến | Thiết kế `proxy_set_header Host` và redirect/canonical host rõ ràng |
| Nginx chạy trong pod không resolve giống node | Pod dùng DNS/network namespace khác host | Kiểm tra tại container/pod thực sự chạy Nginx |
| Sau DNS cutover request mới vẫn vào hệ cũ | Cache TTL, kết nối keepalive, proxy replica chưa hội tụ | Giữ backend cũ trong giai đoạn chuyển tiếp, giám sát từng instance |
| Không tìm thấy IP ở access log | Chưa log biến upstream hoặc request không đi qua `proxy_pass` đó | Bật log đúng `server/location`, kiểm route |
| Thay đổi DNS gây truy cập đích không an toàn | Đích runtime không được kiểm soát, có thể đổi sang private/loopback | Quản lý DNS/egress và allowlist; không nhận hostname tùy ý từ client |

### 14.1. Quy trình chẩn đoán theo lớp

1. **Phân biệt client → Nginx và Nginx → backend.** Client không vào được Nginx là lỗi khác với Nginx không tới được upstream.
2. **Xác định cấu hình đang có hiệu lực:** static name, variable `proxy_pass`, hay upstream `resolve`; đừng suy từ DNS TTL.
3. **Đọc bản ghi A/AAAA thực tế:** dùng DNS resolver tương ứng của Nginx/OS, xem thứ tự/TTL và thời điểm.
4. **Kiểm tra mạng IPv4/IPv6 ở chính runtime Nginx:** route, firewall, port, namespace.
5. **Xem IP được Nginx thử:** `$upstream_addr`, status và thời gian connect.
6. **Đọc error log:** DNS fail, connect refused, unreachable, timeout, TLS handshake error.
7. **Xác định phép retry, passive health và cache DNS:** vì chúng có thể che lỗi peer sau status 200.
8. **Kiểm thử thay đổi có kiểm soát:** thay một record trong DNS lab hoặc reload cấu hình tĩnh, đối chiếu kết quả.
9. **Đánh giá đường quay lui:** giữ backend cũ khả dụng cho tới khi địa chỉ mới được Nginx sử dụng ổn định.

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Một tên, hai địa chỉ

DNS trả:

```text
api.internal.example.test A 10.10.1.11
api.internal.example.test A 10.10.1.12
```

Nginx có:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}
```

**Câu hỏi:** Có thể có bao nhiêu IP được Nginx dùng? Vì sao không thể khẳng định mọi request chỉ kết nối tới `10.10.1.11`?

**Đáp án định hướng:** Tên có thể được phân giải thành nhiều địa chỉ và Nginx dùng các địa chỉ ấy như các peer; tập IP thực tế còn phụ thuộc kết quả phân giải tại lúc cấu hình được nạp. Không có bằng chứng để coi record A đầu tiên luôn là backend duy nhất.

### Bài tập B — TTL không tự cập nhật static upstream

Cấu hình:

```nginx
http {
    resolver 10.96.0.10 valid=10s;

    upstream api_pool {
        server api.internal.example.test:9000;
    }
}
```

DNS đổi IP vào lúc 10:00. Nginx không reload.

**Câu hỏi:** Vì sao nó có thể vẫn kết nối IP cũ? Cần sửa gì để theo dõi biến động DNS trong thời gian chạy?

**Đáp án:** Dòng `server` không có `resolve` nên cách phân giải tĩnh có thể giữ tập IP từ lúc load config; chỉ có `resolver`/`valid` không tự kích hoạt theo dõi. Nếu Nginx hỗ trợ, khai báo `zone`, `resolver` và `server ... resolve;` phù hợp; hoặc dùng dynamic variable proxy_pass/cơ chế cập nhật cấu hình và kiểm thử.

### Bài tập C — Phân biệt client -4 và upstream IPv4

Bạn gọi:

```bash
curl -4 -i http://127.0.0.1:8080/api/health
```

và nhận 200. Đồng nghiệp kết luận Nginx chắc chắn kết nối IPv4 tới backend.

**Vì sao kết luận này chưa đủ?**

**Đáp án:** `-4` ép kết nối **curl → Nginx** dùng IPv4; kết nối **Nginx → backend** là một kết nối khác, có thể dùng A hoặc AAAA tùy cấu hình/route. Cần xem `$upstream_addr` hoặc socket phía Nginx.

### Bài tập D — IPv6 literal

Hãy sửa dòng cấu hình sai:

```nginx
server 2001:db8::11:9000;
```

**Đáp án:**

```nginx
server [2001:db8::11]:9000;
```

Dấu `[ ]` phân biệt địa chỉ IPv6 với phần port. IP là địa chỉ tài liệu nên cần thay khi thực hành.

### Bài tập E — Retry không bảo đảm fallback ngay

Một hostname trả hai địa chỉ: A hoạt động, AAAA không có route IPv6. Nginx có:

```nginx
proxy_next_upstream error timeout;
proxy_next_upstream_tries 2;
```

**Câu hỏi:** Tại sao không thể khẳng định mọi request sẽ thử IPv6 trước rồi IPv4 ngay? Cách kiểm tra nào có giá trị?

**Đáp án:** Lựa chọn peer, kết nối hiện có, trạng thái lỗi, giới hạn retry và tập IP Nginx đang giữ ảnh hưởng thứ tự thử. Ghi `$upstream_addr`/`$upstream_connect_time` và error log trên nhiều request; sửa DNS/route thay vì dựa mãi vào retry.

### Bài tập F — HTTPS upstream sau DNS cutover

Sau khi thêm record AAAA, 20% request HTTPS tới backend lỗi chứng chỉ. DNS A và AAAA đều truy cập TCP thành công.

**Yêu cầu:** đề xuất ít nhất bốn kiểm tra.

**Gợi ý:** thử TLS từng IP với cùng SNI, kiểm SAN/issuer/CA, xác minh `proxy_ssl_server_name` và `proxy_ssl_name`, kiểm HTTP Host, cert deployment trên IPv6 node, log `$upstream_addr`, thời gian hội tụ DNS và lỗi handshake theo peer.

### Bài tập G — Tự đánh giá bảo mật dynamic target

Một nhóm đề xuất:

```nginx
location /proxy {
    proxy_pass http://$arg_host;
}
```

**Hãy nêu ít nhất ba rủi ro và một thiết kế thay thế.**

**Đáp án:** Dữ liệu client có thể điều khiển địa chỉ kết nối dẫn đến SSRF, truy cập host nội bộ, metadata service hoặc đích ngoài; DNS rebinding và biến động IP làm khó kiểm soát, còn query/URI mapping có thể sai. Thay bằng tập backend được operator quản lý, kiểm soát host/port/IP/egress và hợp đồng URL rõ ràng; không cấp quyền tùy ý lựa chọn upstream cho client.

## 16. Checklist trước khi triển khai

- [ ] Đã biết upstream hostname thực sự có bao nhiêu record A và AAAA trong DNS mà Nginx sử dụng.
- [ ] Đã xác nhận IPv4/IPv6 routing, firewall, listener và TLS cho từng địa chỉ dự kiến được chọn.
- [ ] Đã phân biệt DNS của client, DNS của OS/containers và DNS resolver runtime của Nginx.
- [ ] Đã biết tên upstream phân giải tĩnh khi load config hay được theo dõi bằng `resolve`/biến.
- [ ] Không giả định TTL tự buộc cấu hình tĩnh cập nhật; có quy trình reload hoặc cơ chế dynamic đã kiểm chứng.
- [ ] `resolver` trỏ đến DNS thật reachable; `valid`/`resolver_timeout` được chọn theo yêu cầu hội tụ.
- [ ] Với `server ... resolve;`, đã kiểm tra phiên bản/build, `zone` và behavior khi DNS lỗi.
- [ ] Khi cần chỉ dùng IPv4/IPv6, đã kiểm tra hỗ trợ `ipv6=off`/`ipv4=off` và ảnh hưởng của đường phân giải thực tế.
- [ ] `proxy_next_upstream`, timeout và passive health không tạo retry storm hay xử lý trùng request ghi dữ liệu.
- [ ] HTTPS upstream dùng HTTP Host, SNI, certificate name/CA nhất quán trên mọi IP.
- [ ] Không dùng tên miền do client tự nhập làm đích `proxy_pass` nếu thiếu cơ chế bảo vệ SSRF.
- [ ] Log có `$upstream_addr`, status và connect time; có thể phân biệt lỗi IPv4/IPv6.
- [ ] Đã kiểm thử DNS thay IP qua DNS lab, hoặc reload tĩnh, và thấy IP mới trong log upstream.
- [ ] Có thời gian chuyển tiếp đủ dài để không tắt backend cũ trước khi các proxy đã hội tụ.
- [ ] `nginx -t` thành công trước reload và có rollback cấu hình/DNS khi sự cố.

---

### Ghi nhớ

**Một hostname của upstream có thể phân giải thành nhiều IP A/AAAA; Nginx có thể xem chúng như những điểm kết nối khác nhau.** IPv4 và IPv6 không phải hai cách viết của cùng một địa chỉ: network route, listener, firewall và certificate có thể khác, tạo ra lỗi không ổn định theo peer.

**Điểm quan trọng nhất là thời điểm phân giải.** Upstream tĩnh thường lấy IP khi nạp cấu hình và **không tự làm mới chỉ vì TTL DNS hết**. Muốn cập nhật runtime, phải chọn cơ chế được hỗ trợ như `server ... resolve;` với `zone`/`resolver` hoặc hostname được phân giải qua biến, và kiểm thử hành vi theo phiên bản Nginx thực tế.

Đừng suy kết nối upstream từ `dig` hoặc `curl -4/-6` gọi vào Nginx. Hãy đối chiếu câu trả lời DNS, log `$upstream_addr`, timeout/retry, thử kết nối thực tế và chiến lược chuyển đổi IP có kiểm soát để vận hành reverse proxy ổn định.
