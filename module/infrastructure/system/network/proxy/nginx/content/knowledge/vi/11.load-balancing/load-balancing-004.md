# Phân phối theo địa chỉ IP bằng ip_hash trong Nginx

## 1. Vấn đề: cùng một client có nên đi tới cùng backend?

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể tiếp nhận request từ nhiều client rồi phân phối tới các backend phía sau thông qua **upstream**. Ngoài vai trò reverse proxy cho HTTP/HTTPS, các kiến trúc này còn có thể phục vụ WebSocket, gRPC, cache, giới hạn lưu lượng, kiểm soát truy cập và ghi log để chẩn đoán lỗi. Một yêu cầu thường gặp là: *nhiều request từ cùng một client nên ưu tiên đến cùng một backend*.

Giả sử có ba phiên bản ứng dụng:

~~~text
Nginx :443
  |
  +-- app-1 10.20.1.11:8080
  +-- app-2 10.20.1.12:8080
  +-- app-3 10.20.1.13:8080
~~~

Khi dùng round robin mặc định, các request tiếp theo có thể được phân sang các backend khác nhau. Nếu mỗi backend tạm lưu trạng thái phiên trong bộ nhớ riêng, người dùng có thể gặp hiện tượng gián đoạn: đăng nhập trên app-1, request sau chuyển sang app-2 không thấy trạng thái đó.

**ip_hash** là thuật toán cân bằng tải của Nginx giúp các request có cùng khóa địa chỉ IP của client **thường được chọn vào cùng một upstream server**, miễn là danh sách và trạng thái backend tương đối ổn định.

Ví dụ tối thiểu:

~~~nginx
http {
    upstream app_pool {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Chỉ thị **ip_hash** được khai báo **trong khối upstream**. Nó thay cách chọn backend cho những request mà location chuyển đến **app_pool**. Nó **không tự tạo session**, không lưu cookie, không đồng bộ dữ liệu ứng dụng và không biến một backend bị lỗi thành backend khỏe.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích cơ chế ánh xạ IP client đến upstream bằng **ip_hash**.
2. Hiểu khác biệt giữa địa chỉ IPv4, IPv6, NAT và IP sau khi đi qua proxy/load balancer.
3. Cấu hình **upstream** dùng ip_hash cùng **proxy_pass** và logging.
4. Xử lý **RealIP** có giới hạn tin cậy để tránh dồn mọi client vào một backend do Nginx chỉ thấy IP của proxy phía trước.
5. Phân tích tác động của **down**, **max_fails**, **fail_timeout**, retry và thay đổi danh sách server lên affinity.
6. So sánh ip_hash với round robin, **least_conn** và **hash ... consistent**.
7. Kiểm thử, quan sát phân phối và lựa chọn phương án quản lý session phù hợp cho hệ thống thực tế.

## 2. ip_hash là gì?

Nginx HTTP upstream hỗ trợ phương pháp **ip_hash** để quyết định server đích dựa trên địa chỉ client. Các request có cùng khóa IP thường được đưa đến cùng backend trong điều kiện cùng cấu hình và các backend còn khả dụng.

~~~mermaid
flowchart LR
    C1["Client A<br/>IP 198.51.100.24"]
    C2["Client B<br/>IP 203.0.113.42"]
    C3["Client C<br/>IP 203.0.113.72"]
    N["Nginx<br/>upstream ip_hash"]
    U1["app-1"]
    U2["app-2"]
    U3["app-3"]
    C1 --> N
    C2 --> N
    C3 --> N
    N -. "Chọn theo khóa IP" .-> U1
    N -. "Chọn theo khóa IP" .-> U2
    N -. "Chọn theo khóa IP" .-> U3
~~~

Các mũi tên từ Nginx đến backend chỉ là **những đích có thể được chọn**, không khẳng định ba IP cụ thể chắc chắn đi đến ba server khác nhau. Kết quả phụ thuộc thuật toán và tập backend.

### 2.1. ip_hash khác round robin thế nào?

| Tiêu chí | Round robin (mặc định) | ip_hash |
| --- | --- | --- |
| Cơ sở chọn backend | Lần lượt theo cơ chế phân phối và trọng số | Băm khóa IP client |
| Request từ cùng IP | Có thể sang các backend khác nhau | Thường được giữ ở cùng backend |
| Cân bằng khi nhiều người cùng IP NAT | Phân phối theo request | Có thể dồn nhiều người vào cùng backend |
| Trường hợp backend lỗi | Chọn server khả dụng theo quy tắc upstream | Có thể chuyển khách sang server khác, mất tính bám dính ban đầu |
| Cân bằng theo độ bận tức thời | Không trực tiếp đo tải thực | Không trực tiếp đo tải thực |
| Phù hợp nhất | Backend stateless hoặc trạng thái chung | Cần affinity dựa IP và đã hiểu rủi ro của IP chia sẻ |

**Affinity** là sự ưu tiên giữ cùng một đối tượng yêu cầu ở cùng một backend. **Session persistence** là mục tiêu duy trì tính liên tục phiên ứng dụng. ip_hash có thể hỗ trợ mục tiêu thứ hai trong một số kiến trúc, nhưng hai khái niệm **không đồng nghĩa**.

### 2.2. Quy tắc IPv4 và IPv6

Theo hành vi của ip_hash trong Nginx HTTP upstream:

- Với **IPv4**, thuật toán sử dụng **ba octet đầu** của địa chỉ IP để tạo khóa băm.
- Với **IPv6**, thuật toán sử dụng **toàn bộ địa chỉ IPv6**.

Điều đó tạo một hệ quả đáng chú ý:

~~~text
IPv4:
  198.51.100.24   -> các octet dùng làm khóa: 198.51.100
  198.51.100.200  -> các octet dùng làm khóa: 198.51.100
  => Cùng khóa băm của ip_hash.

  198.51.101.24   -> các octet dùng làm khóa: 198.51.101
  => Khóa khác; chưa chắc backend được chọn cũng khác.

IPv6:
  2001:db8::1
  2001:db8::2
  => Hai địa chỉ đầy đủ khác nhau, có thể tạo lựa chọn khác nhau.
~~~

Đây là lý do không nên giới thiệu ip_hash như thuật toán băm **mọi bit địa chỉ IPv4**. Hai client IPv4 khác nhau trong cùng dải /24 có thể được ánh xạ như một nhóm, ngay cả khi chúng không đi qua cùng thiết bị NAT.

**Lưu ý:** Hai khóa khác nhau vẫn có thể băm vào cùng một backend. “Khác IP” không có nghĩa “phải khác server”.

## 3. Cấu hình ip_hash đúng vị trí

### 3.1. Upstream và proxy_pass

~~~nginx
http {
    upstream application_nodes {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        server 10.20.1.13:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application_nodes;
        }
    }
}
~~~

Cấu trúc cần nhớ:

- **upstream application_nodes** định nghĩa nhóm endpoint thực tế; tên nhóm là một định danh nội bộ của Nginx.
- **ip_hash** chọn phương thức phân phối cho nhóm này, thay cho round robin mặc định.
- Mỗi **server** trong upstream là một đích ứng dụng; không nhầm với khối **server** dùng cho virtual host HTTP.
- **proxy_pass http://application_nodes;** khiến location **/api/** gửi request tới backend được thuật toán upstream chọn.
- Những header như **Host**, **X-Real-IP** và **X-Forwarded-For** giúp backend hiểu ngữ cảnh HTTP, nhưng **không thay đổi khóa của ip_hash chỉ nhờ tồn tại ở request gửi đi**.

Cần tránh viết **ip_hash** trong **location**:

~~~nginx
server {
    location /api/ {
        # SAI: ip_hash không hợp lệ tại location.
        # ip_hash;
        proxy_pass http://application_nodes;
    }
}
~~~

Nếu muốn phân phối cùng một nhóm backend theo những thuật toán khác nhau ở các route khác nhau, có thể cần định nghĩa các **upstream group riêng**, với cấu hình và chính sách rõ ràng.

### 3.2. Tại sao không cần dùng biến $remote_addr trong ip_hash?

Tên chỉ thị **ip_hash** không có đối số biểu thức:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

Nó sử dụng thông tin địa chỉ client mà Nginx đang quản lý theo cơ chế upstream. Không phải cú pháp:

~~~nginx
# SAI: không truyền biến cho ip_hash.
# ip_hash $remote_addr;
~~~

Nếu muốn tùy biến khóa băm (ví dụ theo một cookie/session ID được tin cậy), cơ chế **hash $key consistent;** có mục đích khác và cần được nghiên cứu, không biến ip_hash thành hàm nhận biến tùy ý.

### 3.3. Giữ nguyên path khi proxy

~~~nginx
location /api/ {
    proxy_pass http://application_nodes;
}
~~~

Dạng proxy_pass này **không có phần URI thay thế**, nên ở trường hợp thông thường backend nhận **/api/users?id=42** nếu client gọi đường dẫn đó.

Ngược lại:

~~~nginx
location /api/ {
    proxy_pass http://application_nodes/;
}
~~~

Khi có **/** cuối làm URI thay thế, path backend thường thành **/users?id=42**. **ip_hash quyết định backend nào; proxy_pass quyết định cách chuyển request và URI**, là hai vấn đề độc lập.

## 4. Địa chỉ client mà ip_hash thực sự thấy

Hãy xét kiến trúc:

~~~text
Client: 198.51.100.24
   |
   v
Load balancer: 10.20.0.10
   |
   v
Nginx: 10.20.0.20
   |
   +-- app-1
   +-- app-2
~~~

Nếu load balancer sử dụng kết nối TCP thông thường đến Nginx, Nginx **trực tiếp thấy peer 10.20.0.10**, không thấy 198.51.100.24 ở lớp kết nối.

Khi không có xử lý RealIP phù hợp, rất nhiều client đi qua cùng load balancer có thể tạo ra **cùng khóa ip_hash**. Kết quả là tất cả hoặc rất nhiều request bị dồn vào một backend, dù upstream khai báo nhiều server.

| Nguồn request | Peer TCP tới Nginx | Địa chỉ Nginx dùng trước RealIP | Rủi ro |
| --- | --- | --- | --- |
| Client trực tiếp 198.51.100.24 | 198.51.100.24 | 198.51.100.24 | Có thể phân phối theo IP của client. |
| Client A qua LB 10.20.0.10 | 10.20.0.10 | 10.20.0.10 | Client A và B bị gom chung. |
| Client B qua cùng LB 10.20.0.10 | 10.20.0.10 | 10.20.0.10 | Cùng khóa ip_hash nếu chưa khôi phục client IP. |
| Client qua CDN nhiều nút | IP nút CDN khác nhau | IP của CDN tương ứng | Affinity có thể phụ thuộc nút CDN mà client đi qua. |

**Header X-Forwarded-For không tự đổi khóa ip_hash.** Nếu LB gửi header báo IP client nhưng Nginx không áp dụng một cơ chế thay địa chỉ client hiệu lực, ip_hash vẫn nhìn thấy peer của kết nối.

### 4.1. RealIP có thể khôi phục IP gốc với ranh giới tin cậy

Khi có một load balancer được tổ chức kiểm soát, Nginx có thể dùng module **ngx_http_realip_module**:

~~~nginx
http {
    # Chỉ tin IP của load balancer thực sự quản lý.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream application_nodes {
        ip_hash;
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://application_nodes;
        }
    }
}
~~~

Ở kiến trúc đã kiểm soát, các chỉ thị có ý nghĩa:

- **set_real_ip_from 10.20.0.10**: chỉ chấp nhận thông tin thay địa chỉ client từ peer được chỉ định.
- **real_ip_header X-Forwarded-For**: chọn header chứa chuỗi địa chỉ được proxy trước truyền vào.
- **real_ip_recursive on**: khi có nhiều hop đáng tin, tìm địa chỉ không thuộc chuỗi proxy tin cậy phía sau theo quy tắc RealIP.
- Sau khi RealIP điều chỉnh địa chỉ client hiệu lực, các thành phần dựa trên địa chỉ client như **$remote_addr**, **$binary_remote_addr** và việc chọn upstream theo **ip_hash** có thể phản ánh IP client đã khôi phục.

**Giới hạn quan trọng:** chỉ khai báo địa chỉ của những proxy được phép cung cấp thông tin IP client. Nếu LB không xóa XFF giả từ Internet, hoặc Nginx cho phép kết nối trực tiếp tới cổng nội bộ, dữ liệu forwarded có thể bị giả mạo.

### 4.2. Sai lầm nguy hiểm: tin tất cả nguồn

~~~nginx
# KHÔNG dùng kiểu này cho Nginx có đường truy cập không đáng tin:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
~~~

Nếu mọi client đều có quyền tự khai báo IP qua XFF, kẻ tấn công có thể thay đổi IP được dùng để gắn backend, ghi log, kiểm soát truy cập hoặc giới hạn tốc độ. Tác động không dừng ở load balancing.

Đối với LB hỗ trợ **PROXY protocol**, Nginx có thể dùng cơ chế nhận metadata địa chỉ ở tầng kết nối với **listen ... proxy_protocol**, **real_ip_header proxy_protocol** và danh sách peer tin cậy tương ứng. Đó là phương án khác XFF và yêu cầu cả hai phía cấu hình đúng; client HTTP thông thường không được nối trực tiếp vào listener chỉ nhận PROXY protocol.

### 4.3. Phân biệt XFF và khóa ip_hash

~~~nginx
location /api/ {
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://application_nodes;
}
~~~

Dòng **proxy_set_header** định nghĩa thông tin backend nhận được. Nó **không có chức năng** tự xác thực XFF hay tự biến địa chỉ đầu tiên của XFF thành khóa ip_hash.

Khi RealIP đã thay **$remote_addr**, phép nối bằng **$proxy_add_x_forwarded_for** có thể nối **địa chỉ client đã khôi phục** thay vì IP peer ban đầu. Cần hiểu từng header trong toàn bộ chuỗi proxy để tránh các địa chỉ lặp hoặc các diễn giải sai về hop mạng.

## 5. Affinity không phải session lưu trữ bền vững

**Sticky theo IP** rất dễ bị hiểu thành “cùng người dùng luôn đến cùng backend”. Trên thực tế, những điều kiện ấy khác nhau.

### 5.1. Nhiều người dùng chia sẻ một IP

Trường hợp thường gặp:

- Văn phòng hoặc trường học có hàng trăm thiết bị sau một NAT gateway.
- Mạng di động dùng CGNAT, nhiều thuê bao cùng chia sẻ địa chỉ public.
- Proxy công ty, CDN hoặc một lớp gateway khiến Nginx nhìn thấy một số ít IP.
- Nhiều client IPv4 thuộc cùng dải /24, với ip_hash dùng ba octet đầu.

Khi nhóm client dùng cùng khóa, các request có xu hướng **dồn lên cùng backend**, ngay cả khi hệ thống có nhiều backend rảnh. Nginx không biết rằng địa chỉ đó đại diện cho một người hay hàng trăm người.

### 5.2. Một người dùng có thể đổi IP

Một người dùng có thể:

- Chuyển từ Wi-Fi sang mạng di động.
- Bật/tắt VPN.
- Đi qua các đường kết nối proxy/CGNAT khác nhau.
- Được cấp địa chỉ IPv6 khác theo chính sách privacy hoặc thay đổi mạng.
- Chuyển sang một điểm edge khác khi hệ thống nhiều tầng.

Khi IP client hiệu lực đổi, khóa ip_hash có thể đổi và backend được chọn cũng có thể đổi. Không có cam kết session sẽ được giữ.

### 5.3. Mất backend hoặc thay topology

Nếu backend được chọn bị lỗi, bị bảo trì hoặc danh sách backend thay đổi, client có thể được chuyển tới server khác. Nếu session chỉ lưu trong RAM của backend cũ, client có thể mất đăng nhập hoặc mất trạng thái giỏ hàng.

**Chiến lược bền vững hơn:** thiết kế ứng dụng stateless theo khả năng, hoặc đặt session/dữ liệu cần dùng chung vào một kho phù hợp (database, distributed session store) với TTL và chính sách bảo mật. ip_hash nên là một tối ưu định tuyến **phụ trợ**, không phải cách duy nhất bảo đảm đúng dữ liệu người dùng.

| Nhu cầu | ip_hash có giải quyết đầy đủ không? |
| --- | --- |
| Ưu tiên cùng IP tới cùng node | Có thể, trong điều kiện ổn định |
| Đồng bộ session giữa nhiều node | **Không** |
| Bảo đảm người dùng giữ nguyên IP | **Không** |
| Khắc phục session RAM mất khi node bị lỗi | **Không** |
| Cân bằng theo CPU hoặc số request đang xử lý | **Không** |
| Phát hiện chính xác lỗi nghiệp vụ bên trong ứng dụng | **Không** |
| Ghi log node đã xử lý request | Cần cấu hình log và/hoặc backend ID |

## 6. Backend lỗi, down và tác động đến ánh xạ

### 6.1. Đánh dấu một backend đang bảo trì bằng down

Khi cần loại một backend khỏi việc nhận request mới mà vẫn bảo toàn cấu trúc danh sách server trong cấu hình, dùng tham số **down**:

~~~nginx
http {
    upstream application_nodes {
        ip_hash;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080 down;
        server 10.20.1.13:8080;
    }
}
~~~

Với ip_hash, việc **đánh dấu down thay vì xóa hẳn dòng server** là cách thường dùng để giữ ảnh hưởng của việc bảo trì lên phân phối trong phạm vi có thể, bởi vị trí của server trong tập được giữ. Những request vốn hướng tới node bị loại vẫn có thể phải chuyển sang node khác; **không phải mọi client đều chắc chắn được giữ nguyên backend**.

Khi backend quay lại, bỏ **down** sau khi xác nhận ứng dụng khỏe rồi kiểm tra/reload cấu hình. Kế hoạch vận hành cần xem xét việc các session cũ còn tồn tại hay không.

### 6.2. max_fails và fail_timeout

~~~nginx
upstream application_nodes {
    ip_hash;

    server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;
    server 10.20.1.13:8080 max_fails=2 fail_timeout=10s;
}
~~~

Các tham số này liên quan đến cách Nginx xử lý số lần kết nối hoặc giao tiếp không thành công và thời gian tạm coi server không khả dụng, theo các điều kiện lỗi được Nginx tính là thất bại.

- **max_fails=2**: ngưỡng số lần thử không thành công được tính trong khoảng **fail_timeout**.
- **fail_timeout=10s**: khoảng cửa sổ tính lỗi và thời gian Nginx tạm xem node không khả dụng.
- Việc lỗi HTTP cụ thể có được tính là lần thử không thành công hay không phụ thuộc **proxy_next_upstream** và quy tắc của module.

Đây là cơ chế theo dõi thất bại **thụ động**, không phải một active health check gửi request liên tục tới **/health**. Khi backend đang sống nhưng trả 200 với dữ liệu nghiệp vụ sai, ip_hash và các tham số trên không tự phát hiện được.

Không suy ra một request bị lỗi sẽ luôn được retry qua node khác. Khả năng retry phụ thuộc giai đoạn đã gửi request/body/response, HTTP method và chỉ thị proxy_next_upstream. Với POST/PATCH có hiệu ứng phụ, việc thử lại thiếu idempotency có thể tạo thao tác trùng.

### 6.3. Thay danh sách backend có thể đổi kết quả băm

Ví dụ ban đầu:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

Nếu thêm node mới:

~~~nginx
upstream application_nodes {
    ip_hash;
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
    server 10.20.1.13:8080;
}
~~~

Một số khóa IP trước đây vào app-1 hoặc app-2 có thể được gán sang app-3 hoặc giữa các node còn lại. **ip_hash không cung cấp bảo đảm consistent hashing khi thay đổi thành viên**, vì thế không được giả định có thể scale nhóm backend mà tất cả session vẫn giữ nguyên node.

Nếu yêu cầu giảm phạm vi remapping khi thêm/bớt node, hãy tìm hiểu **hash $key consistent** và đánh giá khóa hợp lệ phù hợp hơn với ứng dụng. Nó cũng không thay thế chia sẻ state hoặc health handling.

## 7. ip_hash và trọng số server

Một upstream có backend không đồng đều về cấu hình phần cứng có thể sử dụng tham số **weight** khi phiên bản Nginx hỗ trợ kết hợp với ip_hash:

~~~nginx
upstream application_nodes {
    ip_hash;

    server 10.20.1.11:8080 weight=2;
    server 10.20.1.12:8080 weight=1;
}
~~~

Điều này có thể làm thay đổi tỷ trọng phân bổ **khóa IP** cho các backend; nó **không bảo đảm tỷ lệ request thực tế 2:1**. Nếu một IP NAT tạo hàng trăm request mỗi giây còn nhiều IP khác chỉ tạo vài request, lưu lượng thật có thể lệch rất xa khỏi tỷ trọng weight.

**Thay weight cũng có thể thay đổi ánh xạ** của các IP đang hoạt động. Đánh giá tác động lên session trước khi đổi và thực hiện qua quy trình thử nghiệm phù hợp.

Một số tùy chọn của server upstream không tương thích với mọi thuật toán. Chẳng hạn không nên mặc nhiên ghép **backup** với ip_hash như mô hình round robin thông thường; kiểm tra tài liệu theo phiên bản và kết quả **nginx -t** trước khi áp dụng.

## 8. So sánh ip_hash, least_conn và hash ... consistent

| Cơ chế | Cơ sở quyết định | Lợi ích nổi bật | Đánh đổi |
| --- | --- | --- | --- |
| **round robin** | Phân phối lần lượt theo backend/weight | Đơn giản, hợp với backend stateless | Không có affinity theo IP |
| **least_conn** | Ưu tiên server có ít kết nối đang hoạt động theo quy tắc trọng số | Hữu ích khi thời gian request hoặc giữ kết nối khác nhau | Không bảo đảm session vào cùng node |
| **ip_hash** | Băm địa chỉ IP client (IPv4 ba octet đầu, IPv6 toàn bộ) | Affinity tương đối đơn giản, không cần cookie | NAT, địa chỉ thay đổi, remapping, phân bổ lệch |
| **hash $key** | Băm một khóa được cấu hình | Cho phép chọn khóa có ý nghĩa ứng dụng | Chất lượng khóa và mức tin cậy phụ thuộc cách thiết kế |
| **hash $key consistent** | Băm khóa bằng cơ chế consistent hashing | Có thể giảm lượng khóa bị chuyển node khi thay đổi thành viên | Không loại bỏ hoàn toàn remapping; không bảo đảm session/data persistence |

Ví dụ **least_conn**:

~~~nginx
upstream app_by_connections {
    least_conn;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
}
~~~

Ví dụ **consistent hashing theo một giá trị do hệ thống kiểm soát**:

~~~nginx
http {
    upstream app_by_key {
        hash $request_uri consistent;

        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }
}
~~~

**Không dùng ví dụ này để thực hiện session affinity theo người dùng**: **$request_uri** là URI gốc và query, nhiều người cùng gọi một URI sẽ bị phân chung, còn cùng người gọi nhiều URI có thể vào nhiều node. Nó chỉ minh họa cú pháp và đặc tính khóa của thuật toán.

Khi chọn một cookie hoặc header làm khóa, cần phân tích **client có thể tự thay/giả mạo giá trị hay không**. Một khóa lấy trực tiếp từ input client mà không có xác thực có thể cho phép người dùng cố ý tạo nhiều khóa hoặc dồn lưu lượng vào một node. Đối với session, nên ưu tiên thiết kế state dùng chung hoặc token được xác thực thay vì đặt toàn bộ tính đúng đắn vào load balancer.

## 9. ip_hash với WebSocket, HTTP keepalive, TLS và gRPC

### 9.1. WebSocket

WebSocket thường bắt đầu bằng HTTP request có header Upgrade, sau đó chuyển thành kết nối hai chiều sống lâu. Nginx chọn upstream khi thiết lập kết nối đó. **ip_hash** có thể khiến những lần tạo WebSocket connection mới từ cùng IP được ưu tiên về cùng node, nhưng **không di chuyển kết nối WebSocket đang mở** giữa các node.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_pool {
        ip_hash;
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://ws_pool;
        }
    }
}
~~~

Với kết nối sống lâu, một nhóm lớn người dùng qua cùng NAT có thể tạo hàng nghìn WebSocket trên một node. Thuật toán ip_hash **không cân bằng theo số connection đang hoạt động**. Nếu mục tiêu là giảm skew của connection dài, cần đo thực tế và cân nhắc thuật toán phù hợp khác.

### 9.2. HTTP keepalive

Một client có thể tái sử dụng kết nối HTTP tới Nginx, và Nginx có thể tái sử dụng kết nối tới upstream nếu cấu hình cho phép. **Keepalive** là cơ chế tái sử dụng connection; **ip_hash** là cơ chế lựa chọn upstream peer. Không nên coi giữ một kết nối sống là bảo đảm session persistence khi client mở connection mới hoặc backend thay đổi.

### 9.3. TLS/HTTPS

~~~text
Client -- HTTPS --> Nginx -- HTTP hoặc HTTPS --> Backend
~~~

ip_hash không mã hóa dữ liệu và không quyết định có dùng HTTPS ở chặng backend. Nếu proxy tới HTTPS upstream, cần cấu hình **proxy_pass https://...**, CA tin cậy, xác minh chứng chỉ và SNI theo yêu cầu hệ thống. Nếu các backend có hostname/chứng chỉ khác nhau, kiểm tra tên được dùng cho xác minh TLS. TLS session hoặc cookie của trình duyệt không tự tạo khóa ip_hash mới.

### 9.4. gRPC

gRPC thường sử dụng HTTP/2. Khi đặt Nginx làm gateway cho gRPC, cần dùng module và chỉ thị **grpc_pass** thích hợp thay cho giả định **proxy_pass** HTTP truyền thống chuyển được mọi gRPC method. Kế hoạch cân bằng tải/affinity phải cân nhắc **kết nối HTTP/2 sống lâu và nhiều stream**, bởi số kết nối không đồng nghĩa số RPC.

**ip_hash** có thể là một phần của chính sách chọn nhóm upstream phù hợp, nhưng không tự thay thế routing gRPC, timeout và cân bằng theo tải RPC thực tế.

## 10. Lab: mô phỏng hai backend và thấy ip_hash trong log

Một bài lab hữu ích không chỉ nhìn HTTP status, mà phải thấy **backend nào thực sự xử lý request**.

Giả định có hai ứng dụng HTTP echo, chạy ở **127.0.0.1:3001** và **127.0.0.1:3002**; mỗi ứng dụng trả một định danh khác nhau:

~~~text
GET /whoami trên 127.0.0.1:3001 -> backend=app-1
GET /whoami trên 127.0.0.1:3002 -> backend=app-2
~~~

Đây là giả định của lab, không phải chức năng Nginx tự có nếu backend chưa triển khai endpoint.

### 10.1. Cấu hình Nginx

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format balance_trace
        'remote_addr=$remote_addr '
        'request="$request" '
        'status=$status '
        'backend="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    upstream demo_nodes {
        ip_hash;

        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name balance.lab.test;

        access_log /var/log/nginx/balance-trace.log balance_trace;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }

        location /whoami {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://demo_nodes;
        }
    }
}
~~~

**Kỳ vọng:** khi gửi nhiều request qua cùng địa chỉ kết nối, log thường cho thấy cùng giá trị **backend** nếu không có node lỗi, không thay đổi upstream và không có retry.

### 10.2. Kiểm tra cấu hình và gửi request

~~~bash
# Kiểm tra trước khi áp dụng.
sudo nginx -t

# Xem cấu hình thực tế đã ghép qua include.
sudo nginx -T

# Chỉ reload trong lab và sau khi kiểm tra thành công.
sudo nginx -s reload

# Lặp 6 request để quan sát upstream được chọn.
for i in 1 2 3 4 5 6; do
    curl -sS -H 'Host: balance.lab.test' \
      'http://127.0.0.1:8080/whoami'
    echo
done

# Xem địa chỉ upstream xử lý request.
sudo tail -f /var/log/nginx/balance-trace.log
~~~

Khi client curl ở chính máy Nginx và kết nối qua 127.0.0.1, tất cả request có thể có cùng IP nguồn loopback. Kết quả bám vào một node trong điều kiện ổn định là bình thường, không chứng minh thuật toán cân bằng được giữa nhiều địa chỉ nguồn khác nhau.

Nếu Nginx chạy trong container, đường dẫn log hoặc cách reload có thể khác. **nginx -T** có thể in ra cấu hình nhạy cảm; rà soát trước khi chia sẻ đầu ra.

### 10.3. Thử cùng dải /24 và khác dải /24 bằng RealIP trong môi trường cách ly

Để mô phỏng IP client mà không cần nhiều máy vật lý, có thể cấu hình **chỉ trong lab**, trên listener chỉ bind loopback:

~~~nginx
http {
    # CHỈ CHO LAB: tin 127.0.0.1 như proxy giả lập.
    set_real_ip_from 127.0.0.1;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream demo_nodes {
        ip_hash;
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 127.0.0.1:8080;
        server_name balance.lab.test;

        location = /whoami {
            proxy_pass http://demo_nodes;
        }
    }
}
~~~

Sau khi nạp cấu hình lab này, thử:

~~~bash
# Cùng ba octet đầu của IPv4.
curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 198.51.100.24' \
  http://127.0.0.1:8080/whoami

curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 198.51.100.200' \
  http://127.0.0.1:8080/whoami

# Khác ba octet đầu.
curl -i -H 'Host: balance.lab.test' \
  -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8080/whoami
~~~

Hai địa chỉ **198.51.100.24** và **198.51.100.200** tạo cùng khóa IPv4 của ip_hash nên dự kiến cùng backend, nếu trạng thái cụm không đổi. Địa chỉ **203.0.113.42** có khóa khác nhưng **vẫn có thể được chọn cùng backend**; chỉ với hai backend, va chạm là bình thường.

**Cảnh báo an toàn:** trong mô hình này, curl tự khai báo XFF được chấp nhận vì người thực hành cố tình tin loopback trong một môi trường chỉ nhận kết nối loopback. **Không đưa nguyên cấu hình này lên listener công khai** và không dùng việc tự đặt XFF làm phép thử thực tế cho hệ thống production khi chưa có proxy tin cậy. Sau lab, phục hồi RealIP theo topology thật.

### 10.4. So sánh với round robin

Để quan sát khác biệt, trong **cùng môi trường lab**, thay khối upstream bằng:

~~~nginx
upstream demo_nodes {
    # Bỏ ip_hash: Nginx dùng cách chọn mặc định.
    server 127.0.0.1:3001;
    server 127.0.0.1:3002;
}
~~~

Sau **nginx -t** và reload, thử lại nhiều lần. Khi các backend khỏe, có thể thấy request đến nhiều node hơn so với ip_hash cho cùng nguồn IP. Kết quả thực tế còn chịu ảnh hưởng kết nối, trọng số và lỗi backend, nên dựa vào **$upstream_addr** thay vì chỉ đoán từ thứ tự.

## 11. Quan sát độ cân bằng và phát hiện phân phối lệch

Với ip_hash, câu hỏi quan trọng không chỉ là “cùng IP có vào cùng backend không?” mà còn là “**backend có bị dồn tải không?**”

### 11.1. Các biến log hữu ích

~~~nginx
http {
    log_format iphash_observe
        'client=$remote_addr '
        'original_peer=$realip_remote_addr '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/iphash-access.log iphash_observe;
}
~~~

Ý nghĩa:

| Biến | Cách dùng |
| --- | --- |
| **$remote_addr** | IP client Nginx đang dùng sau cấu hình RealIP, nếu có |
| **$realip_remote_addr** | Peer trước khi RealIP thay đổi, khi RealIP thực sự áp dụng |
| **$upstream_addr** | Backend được thử/chọn; có thể chứa nhiều giá trị khi retry |
| **$upstream_status** | Trạng thái từ upstream; không nhất thiết bằng status cuối gửi client |
| **$upstream_connect_time** | Thời gian kết nối upstream |
| **$upstream_response_time** | Thời gian liên quan tới phản hồi upstream |
| **$request_time** | Thời gian Nginx xử lý request tổng thể |

Chỉ dùng **$upstream_addr** để kết luận “request này đã được xử lý thành công bởi backend nào” có thể thiếu chính xác khi retry. Cần đối chiếu địa chỉ, trạng thái upstream và log của ứng dụng.

**Lưu ý dữ liệu:** địa chỉ IP có thể là dữ liệu cá nhân. Hạn chế thời gian lưu, phạm vi truy cập và tránh ghi token/session cookie không cần thiết vào log.

### 11.2. Metric nên theo dõi

- Số request và tỷ lệ lỗi **theo từng upstream node**.
- Số kết nối đang hoạt động, CPU, RAM và thời gian phản hồi từng backend.
- Phân bố số lượng địa chỉ/khóa IPv4 **/24** và IPv6 thực tế theo node.
- Tỷ lệ **502/503/504**, retry, timeout và upstream bị loại tạm thời.
- Tỷ lệ người dùng phải đăng nhập lại hoặc lỗi session khi thay đổi membership.
- Mức chênh lệch giữa node bận nhất và node rảnh nhất, nhất là khi có NAT/CGNAT.

Không kết luận “ip_hash hoạt động tốt” chỉ vì log 20 request từ một client đều đến cùng server. Một backend có thể bị quá tải vì một nhóm IP tạo lưu lượng lớn.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Tất cả request về một backend | Nginx chỉ thấy IP của LB/CDN, hoặc tất cả client cùng IP/NAT, hoặc chỉ một backend còn khỏe | Ghi **$remote_addr**, **$realip_remote_addr**, **$upstream_addr**, kiểm tra peer thật và backend health |
| Client cùng IP đôi khi sang node khác | Backend ban đầu lỗi/down, thay danh sách/weight, cấu hình Nginx khác nhau giữa các ingress | Đối chiếu log, thời điểm reload, topology và trạng thái upstream |
| Nhiều client trong cùng /24 vào một node | ip_hash chỉ dùng ba octet đầu IPv4 | Xác nhận các địa chỉ nguồn và phân bố dải mạng |
| Session mất sau deploy | Affinity không đồng nghĩa session replication; node mới/old node bị ngắt | Kiểm tra session store, rolling deploy và cơ chế idempotency |
| Client thay Wi-Fi/mobile thì mất đăng nhập | IP nguồn hiệu lực thay đổi | Cân nhắc session store dùng chung thay vì phụ thuộc ip_hash |
| Header XFF chứa IP thật nhưng ip_hash vẫn dồn vào một node | RealIP chưa cấu hình hoặc proxy đứng trước không được tin cậy đúng | Kiểm tra **set_real_ip_from**, **real_ip_header** và tính đúng đắn XFF |
| Kẻ xấu có thể lựa chọn backend bằng XFF | Trusted proxies quá rộng hoặc edge cho phép giả mạo | Thu hẹp trusted IP/CIDR, bảo vệ listener nội bộ, chuẩn hóa XFF |
| **"ip_hash" directive is not allowed here** | Đặt ip_hash ngoài upstream | Chuyển chỉ thị vào khối upstream |
| **nginx -t** lỗi do kết hợp tham số upstream | Dùng lựa chọn không tương thích với thuật toán/phiên bản | Xem thông báo chính xác, đơn giản hóa cấu hình và kiểm tra hỗ trợ của bản Nginx |
| 502/504 khi backend bị loại | Lỗi kết nối/timeout, không có node khả dụng hoặc retry không thể tiếp tục | Đọc error log, upstream status/addr, kiểm tra backend trực tiếp |
| WebSocket lệch tải nghiêm trọng | Một NAT chứa nhiều kết nối dài, ip_hash không xét connection count | Đo active connections theo node; cân nhắc thuật toán khác |
| Bật weight nhưng request không theo tỷ lệ | ip_hash phân phối khóa, request mỗi khóa không đồng đều | Đếm lưu lượng và số connection thực tế, không chỉ số IP |

### Trình tự chẩn đoán khuyến nghị

1. **Nginx có nhận đúng request?** Kiểm tra virtual host, listener và location.
2. **IP nào được dùng?** Đối chiếu peer mạng và địa chỉ hiệu lực sau RealIP.
3. **Upstream nào được chọn?** Xem log **$upstream_addr** và thông tin retry.
4. **Các server có đều khỏe?** Kiểm tra kết nối/timeout/error log của từng node.
5. **Có thay đổi cấu hình?** So sánh danh sách backend, weight và trạng thái **down** trước/sau reload.
6. **Session nằm ở đâu?** Xác minh dữ liệu phiên có chia sẻ hoặc có cách khôi phục khi node đổi không.
7. **Lệch tải do NAT hay workload?** Đếm request và connection theo node thay vì chỉ nhìn số client.
8. **Có giả mạo header không?** Xác định nguồn tin cậy của XFF/PROXY protocol và đường kết nối tới Nginx.

## 13. Những quyết định thiết kế trước production

### 13.1. Khi nào ip_hash có thể là lựa chọn hợp lý?

- Hệ thống có một số backend ổn định, yêu cầu **affinity nhẹ theo địa chỉ IP**.
- Tải không quá lệch do NAT hoặc một số khách hàng lớn.
- Backend có khả năng hoạt động khi client đôi lúc đổi node.
- Kế hoạch failover và thay server không đòi cam kết session ở RAM bất biến.
- IP client hiệu lực được xác định qua một **chuỗi proxy có ranh giới tin cậy**.

### 13.2. Khi nào nên tránh phụ thuộc vào ip_hash?

- Có rất nhiều người dùng đi qua một NAT, CDN hoặc một dải /24 chung.
- Người dùng thường xuyên đổi mạng/IP.
- Backend cần scale thường xuyên, node được thay liên tục.
- Ứng dụng không chịu được việc chuyển node và không có session store chung.
- WebSocket/gRPC connections sống lâu khiến lưu lượng tập trung theo IP.
- Muốn cân bằng theo tài nguyên thực hoặc số kết nối hoạt động hơn là theo địa chỉ.

### 13.3. Tính sẵn sàng và bảo mật

ip_hash không cung cấp **active health check** hoặc **phân quyền**. Vận hành an toàn cần kết hợp:

- Các giới hạn kết nối, timeout và chính sách retry thích hợp cho từng loại endpoint.
- Health assessment của backend, cảnh báo và quy trình đánh dấu node bảo trì.
- TLS/HTTPS trên những chặng yêu cầu mã hóa, xác minh chứng chỉ upstream khi phù hợp.
- Ranh giới tin cậy với XFF/RealIP, chống truy cập trực tiếp các internal proxy.
- Kiểm soát session, upload và nghiệp vụ ở ứng dụng; không dựa hoàn toàn vào affinity.
- Quan sát số request/connection theo node và thử diễn tập khi một backend mất khả dụng.

## 14. Bài tập thực hành

### Bài 1. Dự đoán tính bám dính IPv4

Một nhóm upstream gồm ba backend khỏe chạy **ip_hash**. Client có các IP:

~~~text
A: 198.51.100.24
B: 198.51.100.200
C: 198.51.101.15
D: 203.0.113.42
~~~

Hỏi:

1. Cặp nào chắc chắn dùng **cùng khóa IPv4** của ip_hash?
2. Cặp nào dùng **khóa khác** nhưng vẫn có thể tới cùng backend?
3. Nếu A gửi 1.000 request/giây còn B gửi 1 request/giây, vì sao thuật toán không tự cân bằng lại theo tải?
4. Điều gì có thể xảy ra khi backend vốn nhận A bị đánh dấu down?

### Bài 2. Nginx nằm sau load balancer

Client A và B có IP khác nhau nhưng cùng kết nối qua LB **10.20.0.10**. LB gửi XFF chứa IP client.

1. Nginx không bật RealIP: địa chỉ nào có thể được dùng để băm?
2. Chỉ thêm **proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;** có đủ sửa việc dồn tải không?
3. Hãy đề xuất **set_real_ip_from**, **real_ip_header** theo topology đã kiểm soát.
4. Rủi ro gì nếu dùng **set_real_ip_from 0.0.0.0/0**?

### Bài 3. Bảo trì node và mất session

Ban đầu có **app-1**, **app-2**, **app-3**. Người dùng đang có session trong RAM app-2.

1. Tại sao đánh dấu **app-2 down** không bảo đảm người dùng giữ session?
2. Vì sao giữ dòng server bằng **down** có thể hạn chế tác động lên phân phối so với xóa hẳn?
3. Nếu bổ sung **app-4**, điều gì có thể xảy ra với ánh xạ IP hiện tại?
4. Đề xuất kiến trúc session bền vững hơn.

### Bài 4. Phân tích log dưới tải

Dữ liệu quan sát mẫu:

| Backend | Request/phút | Kết nối đang hoạt động |
| --- | ---: | ---: |
| app-1 | 12.000 | 300 |
| app-2 | 2.000 | 45 |
| app-3 | 1.800 | 40 |

Giả định cả ba có tài nguyên tương đương, đều khỏe và dùng ip_hash. Hãy đề xuất các giả thuyết (NAT, nhiều client cùng /24, một khách lớn, RealIP sai, connection sống lâu) và thứ tự metric/log cần kiểm tra. Không kết luận ip_hash bị lỗi trước khi xác minh đầu vào.

### Câu hỏi tự kiểm tra

1. **ip_hash** phải được đặt trong ngữ cảnh nào?
2. Địa chỉ IPv4 được băm theo toàn bộ bốn octet hay ba octet đầu?
3. Vì sao hai IPv4 khác nhau vẫn có thể tới cùng server?
4. Vì sao nhiều người phía sau một NAT dễ bị dồn vào một backend?
5. Địa chỉ nào được sử dụng khi Nginx đứng sau LB và chưa cấu hình RealIP?
6. **X-Forwarded-For** có tự thay địa chỉ client hiệu lực cho ip_hash không?
7. **set_real_ip_from** nên chứa những IP nào?
8. **down** khác việc xóa hẳn server khỏi upstream như thế nào?
9. Vì sao **ip_hash** không phải session store?
10. ip_hash có giảm bớt số khóa remap khi thêm backend giống **hash ... consistent** không?
11. Với WebSocket, yếu tố nào làm lệch tải dù IP hash “ổn định”?
12. Khi gặp HTTP 502, vì sao không nên kết luận ngay thuật toán ip_hash có lỗi?

## 15. Kiến thức cần ghi nhớ

- **ip_hash** là thuật toán cân bằng tải khai báo trong **upstream**, cố gắng giữ các request có cùng khóa IP client vào cùng backend khi tập server ổn định và khả dụng.
- **IPv4 dùng ba octet đầu; IPv6 dùng toàn bộ địa chỉ**. Nhiều client trong một /24 hoặc sau NAT có thể bị phân cùng node, và tải không nhất thiết cân bằng.
- IP mà Nginx dùng phụ thuộc **đường kết nối thực tế**. Nếu đứng sau LB/CDN, hãy xử lý **RealIP** với danh sách peer tin cậy; gửi XFF sang backend không tự sửa khóa ip_hash.
- **Affinity không phải session persistence tuyệt đối.** Đổi IP, lỗi node, bảo trì, thay weight hoặc thêm/bớt backend có thể thay kết quả chọn server.
- **down** giúp bảo trì mà không xóa vị trí server khỏi cấu hình; retry/failover vẫn phụ thuộc các điều kiện của proxy và tính đúng đắn nghiệp vụ.
- Đánh giá ip_hash bằng log và metric **$remote_addr, $upstream_addr, status, request/connection theo node**. Không chỉ nhìn một vài request từ một client.
- Với session quan trọng, ưu tiên **state dùng chung**, idempotency và khả năng phục hồi ứng dụng; dùng ip_hash như một công cụ định tuyến bổ sung, không như cơ chế đồng bộ dữ liệu.
