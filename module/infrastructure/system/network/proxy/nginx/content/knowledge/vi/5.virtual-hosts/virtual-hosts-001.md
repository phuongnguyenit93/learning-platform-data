# Cấu hình `listen` theo địa chỉ IP, cổng, IPv4 và IPv6

Trong chương **Virtual host** của module **NETWORK_PROXY_NGINX**, directive `listen` xác định **địa chỉ mạng và cổng mà Nginx chấp nhận kết nối** cho một HTTP virtual host. Đây là bước đầu tiên của đường đi từ client đến Nginx, trước khi request được phân phối vào `server`, chọn `location` và có thể chuyển tiếp đến một `upstream`.

Kỹ năng cấu hình `listen` ảnh hưởng trực tiếp đến việc triển khai Nginx làm web server, reverse proxy và load balancer; bật TLS/HTTPS; phục vụ WebSocket, gRPC; giới hạn truy cập; ghi log; và khoanh vùng lỗi kết nối tới các backend.

Sau bài học, bạn có thể:

- Viết `listen` cho một cổng, một địa chỉ IPv4, một địa chỉ IPv6 hoặc các địa chỉ wildcard.
- Phân biệt **socket lắng nghe**, **địa chỉ đích**, **cổng**, **Host header** và **`server_name`**.
- Thiết lập virtual host nhận cả IPv4 và IPv6, đồng thời chọn `default_server` đúng theo từng nhóm địa chỉ/cổng.
- Giải thích `ipv6only`, ý nghĩa của `0.0.0.0` và `[::]`, cũng như trường hợp chỉ cho truy cập từ máy nội bộ.
- Kiểm tra cấu hình bằng `nginx -t`, kiểm tra socket bằng `ss` và thử lưu lượng IPv4/IPv6 bằng `curl`.
- Xác định lỗi nằm ở binding, DNS, firewall, TLS, virtual host hay backend.

## 1. `listen` làm gì trong một virtual host?

Một HTTP `server` thường có ba thành phần khác nhau:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

| Thành phần | Trách nhiệm | Câu hỏi được trả lời |
|---|---|---|
| `listen 8080;` | Chọn địa chỉ/cổng tiếp nhận kết nối HTTP | Client có thể kết nối Nginx qua socket nào? |
| `server_name app.example.test;` | Xác định tên virtual host để chọn `server` phù hợp trong nhóm lắng nghe | Request có hostname nào? |
| `location / { ... }` | Chọn cách xử lý URI bên trong `server` đã được chọn | URI nào được chuyển tiếp? |
| `proxy_pass http://127.0.0.1:9000;` | Chỉ định nơi gửi yêu cầu đến backend | Nginx chuyển request tới dịch vụ nào? |

**`listen` không chứa tên miền:** một `listen 8080;` có thể được dùng bởi nhiều block `server` với các giá trị `server_name` khác nhau. Ngược lại, một `server` có thể có **nhiều dòng `listen`** để phục vụ IPv4, IPv6 hoặc nhiều cổng.

Để Nginx chọn HTTP virtual host, có hai tầng chính:

1. **Địa chỉ đích và cổng** của kết nối đến xác định nhóm `server` có thể xử lý kết nối đó.
2. Trong nhóm này, Nginx xét tên host của request (thường là trường HTTP `Host` hoặc authority phù hợp) để chọn `server_name`; nếu không khớp, áp dụng `default_server` của nhóm địa chỉ/cổng.

Việc chọn server trên kết nối TLS có thêm giai đoạn **SNI trong TLS handshake** trước khi Nginx đọc HTTP request. Vì vậy chứng chỉ TLS có thể được chọn trước khi có header `Host`.

```mermaid
flowchart TD
    C["Client: tạo kết nối đến IP:port"] --> S["Nginx nhận socket ở địa chỉ:port"]
    S --> P["Xác định nhóm HTTP server cho điểm nghe"]
    P --> T{"TLS/HTTPS?"}
    T -->|Có| SNI["TLS handshake: chọn cấu hình theo SNI khi có thể"]
    T -->|Không| H["Đọc HTTP request và tên Host"]
    SNI --> H
    H --> M{"Host khớp server_name?"}
    M -->|Có| V["HTTP virtual host tương ứng"]
    M -->|Không| D["default_server của địa chỉ:port"]
    V --> L["Chọn location và xử lý request"]
    D --> L
```

**Chú ý:** sơ đồ chỉ tóm tắt các giai đoạn quan trọng. Nginx có thể xác định tên server theo request line, SNI và header `Host` ở những giai đoạn khác nhau. Không nên hiểu rằng một `Host` bất kỳ có thể thay đổi mọi tham số đã áp dụng từ trước lúc bắt tay TLS.

## 2. Cú pháp cơ bản của `listen`

Directive `listen` của module HTTP core được đặt bên trong **HTTP `server { ... }`**:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;
    }
}
```

Các mẫu thông dụng:

```nginx
listen 8080;                # Mọi địa chỉ IPv4, cổng 8080
listen 0.0.0.0:8080;        # Tường minh mọi địa chỉ IPv4
listen 127.0.0.1:8080;      # IPv4 loopback, chỉ cục bộ
listen 192.0.2.10:8080;     # Một địa chỉ IPv4 cụ thể (ví dụ tài liệu)
listen [::]:8080;           # IPv6 wildcard, cổng 8080
listen [::1]:8080;          # IPv6 loopback
listen [2001:db8::10]:8080; # Một địa chỉ IPv6 cụ thể (ví dụ tài liệu)
```

Địa chỉ **192.0.2.10** thuộc dải IPv4 dành cho tài liệu và **2001:db8::10** thuộc dải IPv6 dành cho tài liệu. Để chạy thật, phải thay bằng địa chỉ **đã được gán cho giao diện mạng** của máy hoặc cấu hình mạng tương ứng.

### 2.1. Các thành phần của cú pháp

Dạng tổng quát thường gặp:

```text
listen [địa_chỉ][:cổng] [tham_số...];
listen cổng [tham_số...];
```

Nginx còn chấp nhận một số dạng khác, gồm tên host hoặc socket Unix, nhưng bài này tập trung vào IP và port. Các tham số sau cổng có thể gồm `default_server`, `ssl`, `ipv6only=on|off`, `reuseport`, `bind`, `backlog=...`, `proxy_protocol` và những tùy chọn khác tùy phiên bản/nền tảng.

**Lưu ý về `listen 8080;`:** trong ngữ cảnh HTTP, cách viết chỉ có cổng thường tương ứng wildcard IPv4 (`*:8080`). Không nên mặc định nó cũng mở IPv6; nếu muốn dual-stack rõ ràng, khai báo IPv6 riêng.

### 2.2. Dấu ngoặc vuông của IPv6 là bắt buộc khi ghi cùng cổng

Dấu hai chấm `:` xuất hiện bên trong địa chỉ IPv6. Vì vậy Nginx yêu cầu đặt địa chỉ IPv6 trong dấu ngoặc vuông để phân biệt địa chỉ với cổng:

```nginx
# Đúng:
listen [::]:8080;
listen [::1]:8080;
listen [2001:db8::10]:8443 ssl;

# Sai cú pháp/không phải cách diễn đạt IPv6:port hợp lệ:
# listen ::1:8080;
# listen 2001:db8::10:8443;
```

Chỉ ghi `[::1]` mà không có cổng thì Nginx mặc định dùng cổng 80; trong thực hành, viết rõ cổng giúp tránh hiểu nhầm.

### 2.3. Bảng ý nghĩa các cách nghe

| Directive | Phạm vi cổng/địa chỉ đích | Trường hợp sử dụng |
|---|---|---|
| `listen 8080;` | Wildcard IPv4: cổng 8080 | Ứng dụng HTTP minh họa |
| `listen *:8080;` | Wildcard IPv4: cổng 8080 | Viết tường minh wildcard |
| `listen 0.0.0.0:8080;` | Mọi IPv4 trên máy: cổng 8080 | Web server đa giao diện |
| `listen 127.0.0.1:8080;` | Chỉ loopback IPv4 | Công cụ quản trị cục bộ, test |
| `listen 192.0.2.10:8080;` | IPv4 cụ thể | Nhiều IP phục vụ nhiều site |
| `listen [::]:8080;` | Wildcard IPv6: cổng 8080 | Nhận kết nối IPv6 |
| `listen [::1]:8080;` | Chỉ loopback IPv6 | Test IPv6 tại máy |
| `listen [2001:db8::10]:8080;` | IPv6 cụ thể | Virtual host gắn với địa chỉ IPv6 |
| `listen 8443 ssl;` | HTTP trên TLS ở IPv4 cổng 8443 | HTTPS thử nghiệm |

Bảng mô tả ý nghĩa khi địa chỉ/nền tảng được hỗ trợ và socket mở thành công. **Wildcard không vượt qua firewall, NAT, routing hoặc chính sách cloud.**

## 3. Lắng nghe một địa chỉ và lắng nghe mọi địa chỉ

### 3.1. `0.0.0.0`: tất cả IPv4 nội bộ của máy

```nginx
server {
    listen 0.0.0.0:8080;
    server_name app.example.test;
    return 200 "IPv4 wildcard\n";
}
```

`0.0.0.0` ở đây là **địa chỉ bind wildcard**, không phải IP mà client nên gõ để truy cập. Nếu máy có IPv4 `10.0.0.5` và `192.168.1.20`, Nginx có thể chấp nhận kết nối đến cả hai IP trên cổng 8080 khi mạng cho phép.

Không đặt `http://0.0.0.0:8080/` trong hướng dẫn dùng cho client như thể đó là địa chỉ của một máy chủ thực. Client phải dùng một IP có thể định tuyến hoặc tên DNS trỏ tới IP thích hợp.

### 3.2. `127.0.0.1`: chỉ IPv4 loopback

```nginx
server {
    listen 127.0.0.1:8081;
    server_name internal.example.test;
    return 200 "local only\n";
}
```

Client **trên cùng máy/network namespace** có thể kết nối qua `127.0.0.1:8081`; client từ máy khác không trực tiếp đến socket loopback này. Đây là lựa chọn hữu ích cho dịch vụ nội bộ hoặc bài thực hành.

Tuy nhiên, trong **container** thì `127.0.0.1` là loopback của **container đó**. Một container khác hoặc host không mặc nhiên kết nối tới nó bằng `127.0.0.1`. Khi có port publishing, proxy trung gian hoặc network namespace, cần kiểm tra đường đi thực tế.

### 3.3. IP cụ thể: chỉ chấp nhận kết nối đến địa chỉ đã chọn

Ví dụ máy có hai địa chỉ IPv4 thật, một địa chỉ cho web public và một địa chỉ cho ứng dụng nội bộ:

```nginx
http {
    server {
        listen 192.0.2.10:8080;
        server_name site.example.test;
        return 200 "public-address listener\n";
    }

    server {
        listen 192.0.2.20:8080;
        server_name admin.example.test;
        return 200 "admin-address listener\n";
    }
}
```

Các địa chỉ ở trên là **địa chỉ ví dụ**; bản cấu hình chỉ chạy khi chúng được thay bằng IP gắn với máy và port đang dùng. Chọn IP riêng giúp phân tách điểm nghe, nhưng **không tự tạo xác thực hoặc bảo đảm bảo mật**: vẫn cần firewall, phân đoạn mạng, TLS và kiểm soát truy cập tương ứng.

### 3.4. `[::]` và `[::1]` trong IPv6

- `[::]` là wildcard IPv6, tương tự vai trò wildcard của `0.0.0.0` trong IPv4.
- `[::1]` là IPv6 loopback, tương đương chức năng loopback của `127.0.0.1`.
- `[2001:db8::10]` trong bài chỉ là địa chỉ IPv6 dùng để minh họa.

Để IPv6 hoạt động thực sự, máy và môi trường mạng phải hỗ trợ IPv6, có địa chỉ/route cần thiết và quy tắc firewall phù hợp. Một hostname có record AAAA không có nghĩa Nginx đã mở socket IPv6.

## 4. Cấu hình dual-stack IPv4 và IPv6

**Dual-stack** trong bài này nghĩa là một dịch vụ HTTP có thể được truy cập qua cả IPv4 và IPv6.

Một cấu hình rõ ràng và dễ kiểm thử:

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;

        server_name app.example.test;

        location / {
            return 200 "Hello IPv4/IPv6\n";
        }
    }
}
```

- `listen 8080;` nhận kết nối IPv4 cổng 8080.
- `listen [::]:8080;` nhận kết nối IPv6 cổng 8080.
- `server_name` cho phép dùng cùng tên host trên cả hai họ địa chỉ.
- Nếu Nginx và hệ điều hành hỗ trợ, Nginx có thể nhận kết nối từ client chỉ có IPv4 hoặc chỉ có IPv6.

Cấu hình dual-stack ở mức listener **không tự cấp IP IPv6 công khai, thêm bản ghi DNS AAAA hoặc mở cổng trên firewall**. Từng lớp phải được kiểm tra riêng.

### 4.1. `ipv6only` và nguy cơ hiểu sai dual-stack

Trên các phiên bản Nginx hiện đại, tham số `ipv6only` của socket wildcard IPv6 thường mặc định **`on`**:

```nginx
listen [::]:8080 ipv6only=on;
```

Điều này cho biết socket IPv6 đó nhận **IPv6**, không nhận các kết nối IPv4-mapped qua chính socket IPv6. Vì vậy, nếu muốn hỗ trợ IPv4 **và** IPv6 một cách rõ ràng, dùng **hai dòng listen** như ví dụ dual-stack bên trên.

Một lựa chọn khác là:

```nginx
listen [::]:8080 ipv6only=off;
```

Nếu hệ điều hành hỗ trợ, thiết lập này cho phép socket IPv6 wildcard cũng nhận kết nối IPv4 thông qua địa chỉ IPv4-mapped. Nhưng hành vi phụ thuộc nền tảng; việc kết hợp thêm socket IPv4 cùng cổng có thể gây xung đột bind. Đây không phải cấu hình cần ưu tiên trong bài nhập môn.

**Quan trọng:** `ipv6only` là tùy chọn của listening socket wildcard IPv6 và chỉ có thể được thiết lập theo giới hạn của vòng đời socket khi Nginx khởi động. Đừng đặt nhiều cấu hình trái ngược cho cùng listener, hoặc giả định thay đổi này luôn áp dụng suôn sẻ qua reload. Ưu tiên thiết kế có hai `listen` tường minh.

### 4.2. DNS A và AAAA liên quan thế nào?

Một tên miền dual-stack có thể có hai bản ghi:

```text
app.example.test.    A      192.0.2.10
app.example.test.    AAAA   2001:db8::10
```

Các IP chỉ dùng làm ví dụ. DNS trả về địa chỉ để client quyết định nơi kết nối; **Nginx không dựa vào bản ghi A/AAAA để tự chọn cổng nghe**. Listener phải phù hợp với địa chỉ IP thật ở máy hoặc thiết bị mạng phía trước.

Nếu hostname có AAAA nhưng Nginx/firewall không hỗ trợ IPv6, một số client có thể gặp lỗi hoặc độ trễ khi thử IPv6 trước IPv4, tùy cơ chế fallback.

### 4.3. Thử IPv4 và IPv6 trên loopback

Có thể dùng một cấu hình dễ kiểm chứng trên chính máy đã bật IPv6:

```nginx
http {
    server {
        listen 127.0.0.1:8080;
        listen [::1]:8080;
        server_name app.example.test;
        return 200 "dual-loopback OK\n";
    }
}
```

Sau khi kiểm tra và nạp cấu hình vào Nginx trong môi trường thử nghiệm:

```bash
curl -4 -H 'Host: app.example.test' http://127.0.0.1:8080/
curl -6 -g -H 'Host: app.example.test' 'http://[::1]:8080/'
```

`curl -4` và `curl -6` kiểm tra đường đi theo từng họ IP. `-g` vô hiệu hóa chức năng globbing của URL và giúp dùng dấu ngoặc vuông của IPv6 literal rõ ràng.

Nếu máy chưa bật IPv6 loopback, bài kiểm tra thứ hai có thể thất bại dù cấu hình HTTP logic đúng. Hãy xem thông báo cụ thể và trạng thái listener trước khi kết luận nguyên nhân.

## 5. Nhiều virtual host chia sẻ cùng IP và cổng

Nhiều website có thể cùng nhận kết nối ở cổng 8080 của một địa chỉ IP. Việc chọn website được thực hiện theo tên host.

```nginx
http {
    server {
        listen 8080;
        server_name shop.example.test;
        return 200 "SHOP\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

Hai block `server` cùng nghe cổng 8080. Khi request đến, Nginx xét tên host để chọn một block phù hợp. Một tên không khớp sẽ được xử lý bởi **default server** tương ứng.

Với cùng nhóm địa chỉ/cổng, thứ tự ưu tiên tên server cơ bản có thể gồm: tên chính xác, wildcard phù hợp nhất, sau đó biểu thức chính quy theo quy tắc của Nginx. Phần quan trọng của bài này là: **cả hai server phải thuộc nhóm `listen` phù hợp trước khi xét tên**.

### 5.1. `default_server` là mặc định của địa chỉ/cổng

`default_server` được khai báo trên `listen`:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "Unknown virtual host\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

Nếu client gửi request đến cổng 8080 mà tên host không khớp `api.example.test`, Nginx chuyển request cho server được gắn `default_server`.

**`server_name _;` không có ý nghĩa đặc biệt “bắt tất cả tên miền”.** Dấu gạch dưới thường được dùng làm tên không thực tế trong cấu hình fallback, còn vai trò mặc định đến từ **`listen ... default_server`**.

Nếu không có khai báo `default_server` cho nhóm địa chỉ/cổng, server đầu tiên trong nhóm tương ứng thường được dùng làm mặc định. Chủ động chỉ định `default_server` giúp giảm phụ thuộc vào thứ tự file `include`.

### 5.2. Mặc định theo từng địa chỉ/cổng, không phải toàn Nginx

Một máy có thể có các default server khác nhau:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "Unknown HTTP host\n";
    }

    server {
        listen 8443 ssl default_server;
        server_name _;
        ssl_certificate /etc/nginx/tls/default.crt;
        ssl_certificate_key /etc/nginx/tls/default.key;
        return 404 "Unknown HTTPS host\n";
    }
}
```

Cấu hình trên chỉ minh họa context; cần certificate/key thực tế và module TLS để chạy. HTTP cổng 8080 và HTTPS cổng 8443 có **mặc định riêng**. Cũng có thể đặt mặc định riêng cho IPv4 và IPv6 của cùng một cổng.

Không được khai báo **hai `default_server` cho cùng một nhóm địa chỉ/cổng**; Nginx sẽ báo cấu hình trùng mặc định.

### 5.3. Thử chọn host mà chưa sửa DNS

Dùng `curl` với header `Host`:

```bash
curl -v -H 'Host: shop.example.test' http://127.0.0.1:8080/
curl -v -H 'Host: api.example.test' http://127.0.0.1:8080/
curl -v -H 'Host: unknown.example.test' http://127.0.0.1:8080/
```

Cách này kiểm tra HTTP Host routing đến **IP 127.0.0.1**, không kiểm tra xem DNS thật có bản ghi hay chưa.

Một lựa chọn dễ đọc hơn khi muốn URL chứa đúng hostname là `--resolve`:

```bash
curl --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/
```

`--resolve` chỉ ánh xạ hostname:port sang IP cho request thử này; nó không sửa DNS hệ thống. Với HTTPS, cách này còn hữu ích vì hostname trong URL được dùng cho việc kiểm tra certificate/SNI theo mặc định.

## 6. Virtual host theo địa chỉ IP: phân tách điểm nghe

Khi có nhiều IP trên cùng server, có thể đặt listener riêng cho từng địa chỉ:

```nginx
http {
    server {
        listen 192.0.2.10:8080 default_server;
        server_name web.example.test;
        return 200 "WEB ADDRESS\n";
    }

    server {
        listen 192.0.2.20:8080 default_server;
        server_name admin.example.test;
        return 200 "ADMIN ADDRESS\n";
    }
}
```

Về nguyên tắc, một request đến **IP 192.0.2.10:8080** sẽ thuộc nhóm listener tương ứng địa chỉ đó; không được tự động chuyển sang server chỉ khai báo nghe **192.0.2.20:8080** chỉ vì header `Host` ghi `admin.example.test`.

Bảng minh họa logic chọn server với hai IP đã gán thật:

| IP đích:port | HTTP Host | Server dự kiến |
|---|---|---|
| `192.0.2.10:8080` | `web.example.test` | `WEB ADDRESS` |
| `192.0.2.10:8080` | `admin.example.test` | Default của `192.0.2.10:8080` |
| `192.0.2.20:8080` | `admin.example.test` | `ADMIN ADDRESS` |
| `192.0.2.20:8080` | `web.example.test` | Default của `192.0.2.20:8080` |

Trong bảng này, mỗi IP có một server riêng và server đó cũng là mặc định của địa chỉ/cổng của mình. Trên một IP có thể khai báo nhiều tên virtual host cùng nghe.

**Điểm cần kiểm tra:** lắng nghe IP cụ thể đòi hỏi IP có sẵn trong môi trường ở thời điểm bind, trừ những cơ chế hệ điều hành cho phép bind địa chỉ chưa gán được cấu hình riêng. Với thực hành thông thường, hãy xác minh IP đã được gán trước khi khởi động.

### Khi có cả wildcard và IP cụ thể cùng cổng

Nginx tối ưu cách tạo listening socket. Khi vừa có cấu hình `*:8080` vừa có `192.0.2.10:8080`, Nginx có thể chỉ tạo socket wildcard cho cổng đó và phân biệt địa chỉ đích của kết nối bằng thông tin kernel cung cấp.

Tùy chọn `bind` có thể buộc tạo socket bind riêng cho một địa chỉ/cổng:

```nginx
listen 192.0.2.10:8080 bind;
```

Nhưng không nên thêm `bind` một cách máy móc: việc mở riêng nhiều socket trên cùng cổng có thể chịu ảnh hưởng của nền tảng, wildcard và tham số socket. Cần đọc tài liệu `listen` và kiểm tra socket thật nếu sử dụng.

## 7. Kết hợp `listen` với HTTPS/TLS

HTTP thường dùng cổng 80 và HTTPS thường dùng cổng 443, nhưng đây là **quy ước**, không phải giới hạn cú pháp. Có thể thử HTTPS trên cổng 8443:

```nginx
http {
    server {
        listen 8443 ssl;
        listen [::]:8443 ssl;

        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Điều kiện chạy:

- Nginx phải được build/nạp với khả năng xử lý HTTP SSL tương ứng.
- File certificate/private key phải tồn tại, hợp lệ và quyền truy cập phù hợp.
- Firewall và hệ thống mạng phải cho phép cổng 8443.
- Nếu client dùng tên miền thật, chứng chỉ phải hợp lệ cho tên đó.
- Nếu backend không chạy tại `127.0.0.1:9000`, request proxy có thể nhận 502/504 dù TLS và listener vẫn hoạt động.

Không bật `ssl` cùng cổng nếu client dự kiến gửi **HTTP thuần** đến đó. Khi dùng `listen 8443 ssl;`, client phải truy cập theo `https://...:8443/`.

### 7.1. Một IP/cổng HTTPS phục vụ nhiều tên miền

Có thể có nhiều block cùng `listen 443 ssl;` nhưng khác `server_name` và chứng chỉ. Client TLS thường gửi **SNI** để Nginx chọn cấu hình/chứng chỉ thích hợp trong handshake. Sau đó Nginx xử lý HTTP request và tên host.

Nếu client không gửi SNI, gửi tên không khớp hoặc dùng IP trực tiếp, server mặc định của địa chỉ/cổng sẽ quyết định nhiều phần của quá trình bắt tay. Vì thế certificate ở default HTTPS server cần được thiết kế cẩn thận; không nên dựa vào header `Host` để sửa chứng chỉ đã gửi.

### 7.2. Đừng gắn `http2`/`quic` tùy tiện trên `listen`

Ở các phiên bản mới, tham số `http2` trong `listen` đã được khuyến nghị thay bằng directive `http2 on;` ở các ngữ cảnh mà phiên bản hỗ trợ. `quic` gắn với HTTP/3 trên UDP và đòi hỏi hỗ trợ build, TLS, port và cấu hình phù hợp.

Bài học về `listen` tập trung vào IP, port và loại traffic. Đừng sao chép tham số từ một ví dụ HTTP/3 hoặc PROXY protocol sang listener HTTP/1.1 nếu chưa hiểu giao thức phía client.

## 8. Ba cấu hình thực hành từ đơn giản đến thực tế

### Ví dụ A. Chỉ thử trên máy, không mở ra mạng LAN

Tạo file cấu hình **độc lập** cho môi trường thực hành, dùng cổng 8080 để tránh cần quyền bind cổng thấp:

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8080 default_server;
        listen [::1]:8080 default_server;

        server_name localhost;
        default_type text/plain;

        return 200 "Local listener OK\n";
    }
}
```

Điều kiện: Nginx hỗ trợ IPv6 loopback; nếu môi trường không có IPv6, tạm bỏ dòng `listen [::1]:8080 default_server;` để thử IPv4 trước.

Kiểm tra:

```bash
nginx -t -c /duong-dan-day-du/nginx-lab.conf
curl -4 http://127.0.0.1:8080/
curl -6 -g 'http://[::1]:8080/'
```

**Lưu ý:** `nginx -t` chỉ kiểm tra, **không khởi chạy hoặc reload** Nginx. Hai lệnh `curl` chỉ thành công sau khi cấu hình này thực sự được Nginx đang chạy nạp, chẳng hạn khởi động phiên thử riêng hoặc reload service phù hợp.

Không chạy thêm Nginx riêng dùng cùng cổng 8080 với Nginx đang phục vụ ở cổng đó; hãy dùng cổng khác hoặc ngừng phiên thử cũ để tránh xung đột.

### Ví dụ B. Dual-stack và hai tên virtual host

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Fallback khi hostname không khớp.
    server {
        listen 8080 default_server;
        listen [::]:8080 default_server;

        server_name _;
        default_type text/plain;
        return 404 "No matching virtual host\n";
    }

    # Website tĩnh.
    server {
        listen 8080;
        listen [::]:8080;

        server_name www.example.test;
        root /srv/www;
        index index.html;
    }

    # Reverse proxy tới API nội bộ.
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        listen [::]:8080;

        server_name api.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }
    }
}
```

Điều kiện chạy thực tế: `/srv/www` phải tồn tại và có nội dung/phân quyền phù hợp; backend API cần chạy ở `127.0.0.1:9000`. Chú ý tất cả HTTP `server` đều khai báo **cả IPv4 và IPv6**; fallback cũng có `default_server` cho từng họ.

Nếu chỉ một virtual host có `listen [::]:8080;`, request IPv6 có thể được định tuyến khác request IPv4 dù hostname giống nhau. Hãy kiểm tra đồng nhất các dòng `listen` khi muốn mỗi tên miền hoạt động trên cả hai họ IP.

### Ví dụ C. Public site và endpoint quản trị chỉ trên loopback

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;
        server_name public.example.test;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }

    server {
        listen 127.0.0.1:8081;
        listen [::1]:8081;
        server_name admin.example.test;

        location /health {
            return 200 "healthy\n";
        }
    }
}
```

Đường `/health` trên cổng 8081 chỉ nhận kết nối trực tiếp từ loopback tương ứng. Nếu có firewall, sidecar, port-forwarding hoặc proxy khác, chúng có thể tạo đường truy cập gián tiếp; dùng cơ chế xác thực phù hợp cho chức năng quản trị thực sự.

**Phân biệt:** `listen` quyết định điểm mạng nhận kết nối; `allow`/`deny`, xác thực và các chính sách khác quyết định truy cập nào được chấp nhận ở tầng ứng dụng. Chúng phục vụ những mục tiêu bổ sung cho nhau.

## 9. Quy trình kiểm tra cấu hình và trạng thái lắng nghe

### 9.1. Xác định binary và file cấu hình

```bash
command -v nginx
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

`nginx -V` cho biết thông tin build và `--conf-path` mặc định; service có thể dùng đường dẫn khác qua `-c`. Khi không chắc Nginx đang đọc file nào, đối chiếu cách khởi chạy hoặc kiểm tra `nginx -T` (lưu ý có thể in cấu hình nhạy cảm).

### 9.2. Kiểm tra và nạp cấu hình

```bash
nginx -t
nginx -s reload
```

Chỉ reload nếu `nginx -t` thành công và bạn đang thao tác đúng Nginx cần cập nhật. Lỗi cú pháp hoặc bind có thể phát sinh ở những giai đoạn khác nhau: `-t` kiểm tra cấu hình và một số tài nguyên, còn việc mở listening socket phải được quan sát khi Nginx bắt đầu áp dụng.

Nếu hai server dùng `default_server` trùng trên cùng địa chỉ/cổng, cấu hình có thể báo lỗi dạng `duplicate default server`. Nếu IP không tồn tại hoặc cổng đã bị chiếm, lỗi binding có thể ghi `Cannot assign requested address` hoặc `Address already in use`.

### 9.3. Xem socket đang mở trên Linux

```bash
ss -lntp
ss -lntp '( sport = :8080 )'
```

Ý nghĩa các trường có thể thấy:

- `127.0.0.1:8080`: loopback IPv4.
- `0.0.0.0:8080`: wildcard IPv4.
- `[::1]:8080`: loopback IPv6 (cách hiển thị phụ thuộc công cụ).
- `[::]:8080`: wildcard IPv6.

Một dòng `[::]:8080` trong output socket **không đủ để khẳng định nó cũng nhận IPv4**; cần kiểm tra `ipv6only` và thử cả hai họ IP.

Dùng `ss` để kiểm tra cổng có listener, rồi kết hợp `curl` để xác minh đường đi thực tế. Có thể cần quyền thích hợp để thấy thông tin PID/process.

### 9.4. Thử địa chỉ và Host độc lập

Với cấu hình nghe cổng 8080 và `server_name api.example.test`:

```bash
# Kết nối qua IPv4 loopback; đặt Host tường minh.
curl -4 -v -H 'Host: api.example.test' http://127.0.0.1:8080/

# Kết nối qua IPv6 loopback; giữ nguyên Host.
curl -6 -g -v -H 'Host: api.example.test' 'http://[::1]:8080/'

# Ép hostname trong URL trỏ đến IPv4 kiểm thử, không cần DNS.
curl -v --resolve api.example.test:8080:127.0.0.1 \
    http://api.example.test:8080/
```

Nếu đang kiểm tra từ máy khác, thay loopback bằng **IP reachable của server**, và xác nhận firewall/routing cho cổng 8080.

Với HTTPS cần kiểm tra thêm SNI và chứng chỉ. Dùng hostname thật trong URL hoặc `curl --resolve` để giữ đúng hostname trong TLS handshake. Đừng coi `curl -k` là bằng chứng chứng chỉ hợp lệ: tham số đó bỏ qua bước xác minh chứng chỉ.

## 10. Phân loại lỗi theo lớp mạng và cấu hình

| Triệu chứng | Điều có thể đang xảy ra | Kiểm tra đầu tiên |
|---|---|---|
| `nginx -t` báo `invalid parameter` tại `listen` | Sai cú pháp hoặc tham số không hỗ trợ | Đọc đúng dòng `listen` và phiên bản/bản build |
| `nginx -t` báo `duplicate default server` | Hai block đánh dấu mặc định cho cùng nhóm IP:port | Tìm toàn bộ `listen ... default_server` trong cấu hình |
| Nginx báo `Address already in use` | Port/socket bị tiến trình hoặc cấu hình khác giữ | `ss -lntp`, đối chiếu IP:port và tiến trình |
| Nginx báo `Cannot assign requested address` | Bind IP chưa có trong môi trường | Kiểm tra danh sách địa chỉ giao diện, cách cấu hình container |
| IPv4 hoạt động, IPv6 thất bại | Chưa có IPv6 listener, IPv6 disabled, routing/firewall thiếu | `ss -lntp`, `curl -6`, địa chỉ và route IPv6 |
| IPv6 hoạt động, IPv4 thất bại | Chỉ có `[::]` với `ipv6only=on`, thiếu listener IPv4 | Kiểm tra cả `listen 8080;` và `listen [::]:8080;` |
| Cổng nghe đúng nhưng request vào site khác | Host không khớp hoặc request thuộc default server khác | Gửi đúng header `Host`, xem các `listen`/`server_name` |
| Truy cập trong máy được, bên ngoài timeout | Firewall, security group, NAT, route hoặc interface khác | Kiểm tra đường mạng và IP reachable |
| HTTPS báo lỗi chứng chỉ | SNI/default HTTPS server/certificate không phù hợp | Thử URL theo hostname và kiểm tra TLS |
| Nginx nhận request nhưng trả 502 | Lỗi liên lạc hoặc phản hồi từ upstream | Kiểm tra backend, `proxy_pass` và error log |
| Nginx nhận request nhưng trả 504 | Timeout khi làm việc với upstream | Đối chiếu backend latency, timeout và network |
| HTTP đến cổng TLS không thành công | Giao thức client không trùng `listen ... ssl` | So sánh `http://` với `https://` và cổng |

### 10.1. Không nhầm lỗi listener với lỗi backend

Một cấu hình `listen 8080;` có thể hoàn toàn đúng, nhưng request tới `/api/` vẫn trả `502 Bad Gateway` do backend tắt hoặc sai địa chỉ trong `proxy_pass`. Khi đó Nginx **đã nhận kết nối**; lỗi nằm ở bước sau.

Tương tự, một request tới hostname không khớp có thể được default server trả `404`. Đây là **hành vi định tuyến**, không chứng minh cổng hoặc IPv6 bị hỏng.

### 10.2. Cổng mở không đồng nghĩa cổng được truy cập từ Internet

`ss -lntp` chứng minh socket tồn tại trên máy. Client bên ngoài cần đi qua thêm các lớp:

```text
Client → DNS (A/AAAA) → mạng/route/NAT → firewall/load balancer
       → địa chỉ:port mà Nginx listen → HTTP Host/SNI
       → location → upstream/backend
```

Chẩn đoán theo đúng chuỗi này giúp tránh việc sửa `server_name` khi vấn đề thật là địa chỉ IPv6 chưa được route, hoặc chỉnh `listen` khi backend bị timeout.

## 11. Một số tham số `listen` mở rộng

Ngoài IP, port và `default_server`, `listen` còn có thể nhận các tham số liên quan socket/giao thức:

| Tham số | Vai trò | Điều cần cân nhắc |
|---|---|---|
| `ssl` | Chấp nhận HTTPS/TLS trên listener HTTP | Cần module SSL và chứng chỉ hợp lệ |
| `default_server` | Chọn mặc định cho địa chỉ:port | Chỉ một default cho cùng nhóm |
| `ipv6only=on/off` | Kiểm soát socket wildcard IPv6 có nhận IPv4-mapped không | Mặc định thường `on`; phụ thuộc nền tảng |
| `reuseport` | Cho phép tạo socket lắng nghe riêng theo worker trên nền tảng hỗ trợ | Cần đánh giá hệ điều hành, bảo mật và hành vi phân phối kết nối |
| `backlog=...` | Điều chỉnh hàng đợi pending connection ở cấp socket | Chịu ảnh hưởng giới hạn kernel; không phải số request/giây |
| `bind` | Yêu cầu bind riêng một địa chỉ:port | Có thể ảnh hưởng cách kết hợp wildcard và IP cụ thể |
| `proxy_protocol` | Yêu cầu nhận metadata kết nối từ proxy đứng trước | Client/proxy phía trước cũng phải gửi PROXY protocol |
| `quic` | Chấp nhận QUIC cho cấu hình hỗ trợ HTTP/3 | Đòi hỏi phiên bản/build tương thích và đường UDP/TLS phù hợp |

Không nên bật các tham số này theo thói quen. Chẳng hạn, nếu thêm `proxy_protocol` nhưng client gửi HTTP bình thường trực tiếp, request có thể thất bại vì Nginx đang chờ header PROXY protocol thay vì HTTP thuần.

Một số tham số socket chỉ được xác định một lần cho cùng địa chỉ/cổng, và tính hỗ trợ thay đổi theo phiên bản/bản build/nền tảng. Khi dùng đặc tính ít phổ biến, đọc tài liệu chính thức của phiên bản đang triển khai và kiểm tra từ kernel thực tế.

## 12. Bài tập ứng dụng và đáp án

### Bài tập 1. Xác định listener

Phân loại từng dòng:

```nginx
listen 127.0.0.1:9000;
listen 9000;
listen [::1]:9000;
listen [::]:9000;
listen 192.0.2.10:9000;
```

**Đáp án:**

1. Chỉ nhận kết nối IPv4 loopback cổng 9000.
2. Nhận ở wildcard IPv4 cổng 9000.
3. Chỉ nhận kết nối IPv6 loopback cổng 9000.
4. Nhận ở wildcard IPv6 cổng 9000; với mặc định hiện đại `ipv6only=on`, không coi đây là socket IPv4.
5. Chỉ nhận kết nối IPv4 đến địa chỉ 192.0.2.10 cổng 9000, với điều kiện IP đã gán/bind được trong môi trường.

### Bài tập 2. Sửa cấu hình để hỗ trợ cả IPv4 và IPv6

Cấu hình đang có:

```nginx
http {
    server {
        listen 8080;
        server_name service.example.test;
        return 200 "OK\n";
    }
}
```

**Yêu cầu:** giữ cổng 8080, thêm IPv6.

**Đáp án:**

```nginx
http {
    server {
        listen 8080;
        listen [::]:8080;
        server_name service.example.test;
        return 200 "OK\n";
    }
}
```

Sau khi nạp cấu hình, thử `curl -4` và `curl -6`. Nếu không có IPv6 trên máy hoặc trong mạng, việc thêm listener chưa đủ tạo kết nối từ Internet.

### Bài tập 3. Chọn virtual host theo Host

Cho cấu hình:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404 "DEFAULT\n";
    }

    server {
        listen 8080;
        server_name shop.example.test;
        return 200 "SHOP\n";
    }

    server {
        listen 8080;
        server_name api.example.test;
        return 200 "API\n";
    }
}
```

Dự đoán kết quả:

| HTTP Host | Response dự kiến |
|---|---|
| `shop.example.test` | `200 SHOP` |
| `api.example.test` | `200 API` |
| `unknown.example.test` | `404 DEFAULT` |
| Không có Host phù hợp | Server mặc định: `404 DEFAULT` |

Đáp án xuất phát từ việc ba server chia sẻ **cùng nhóm IPv4/cổng 8080** và chỉ một server có `default_server`.

### Bài tập 4. Sửa lỗi dual-stack thiếu default của IPv6

Cấu hình thử nghiệm:

```nginx
http {
    server {
        listen 8080 default_server;
        server_name _;
        return 404;
    }

    server {
        listen 8080;
        listen [::]:8080;
        server_name app.example.test;
        return 200 "APP\n";
    }
}
```

**Câu hỏi:** request IPv6 đến `[::]:8080` với hostname lạ có chắc nhận 404 từ fallback không?

**Đáp án:** không. Server fallback chỉ khai báo IPv4 cổng 8080; với IPv6 cổng 8080, server `app.example.test` là server duy nhất và sẽ xử lý request. Nếu muốn fallback cho cả hai họ IP, thêm `listen [::]:8080 default_server;` vào block fallback.

### Bài tập 5. Phân biệt lỗi

**Tình huống:** `curl -4` tới API trả 502, `curl -6` báo không kết nối được. Cần kiểm tra những gì?

**Gợi ý đáp án:** tách thành hai nhánh. Với IPv4, request đã đến Nginx nên kiểm tra `proxy_pass`, log và trạng thái backend. Với IPv6, kiểm tra `listen [::]:port`, trạng thái socket, IPv6 trên host, route và firewall. Hai biểu hiện không nhất thiết có cùng nguyên nhân.

## 13. Ghi nhớ trước khi triển khai

Khi thiết kế virtual host, hãy trả lời lần lượt các câu hỏi:

1. **Kết nối đến địa chỉ nào?** Một IP cụ thể, loopback hay wildcard?
2. **Cổng nào đang phục vụ?** Cổng HTTP/HTTPS hoặc cổng ứng dụng riêng?
3. **Cần IPv4, IPv6 hay cả hai?** Hãy khai báo cả hai listener khi cần dual-stack rõ ràng.
4. **Tên miền nào thuộc từng IP:port?** Kiểm tra `server_name` và fallback `default_server`.
5. **Protocol trên listener là gì?** HTTP thường, HTTPS/TLS, HTTP/2 hoặc các giao thức khác khi có hỗ trợ?
6. **Mạng có cho kết nối đi vào không?** DNS, routing, firewall, NAT và cấu hình container.
7. **Request sau đó đi đâu?** Chọn `location`, upstream, proxy, cache hoặc trả file tĩnh.

**Thực hành tối thiểu:** kiểm tra `nginx -t`, quan sát listener với `ss -lntp`, thử `curl -4`/`curl -6` và gửi HTTP Host chính xác. Chỉ sau khi xác nhận client đã đến đúng virtual host mới tiếp tục điều tra `proxy_pass`, cân bằng tải, TLS/HTTPS hoặc hiệu năng backend.

## Tài liệu tham khảo

- [Nginx: Module ngx_http_core_module — directive `listen`](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
- [Nginx: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx: Server names](https://nginx.org/en/docs/http/server_names.html)
