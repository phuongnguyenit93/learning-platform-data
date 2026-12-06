# Thứ tự chọn virtual host qua listen, SNI và Host

Một máy chủ Nginx có thể đồng thời phục vụ nhiều website và API, chẳng hạn **shop.example.test**, **admin.example.test** và **api.example.test**, dù tất cả cùng trỏ về một địa chỉ IP. Khi request đến, Nginx phải xác định **server block (virtual host) nào xử lý nó**. Quyết định này diễn ra theo nhiều giai đoạn: trước tiên là **địa chỉ/cổng lắng nghe (listen)**, tiếp theo là **SNI trong TLS handshake nếu dùng HTTPS**, rồi đến **tên máy chủ trong HTTP request (Host hoặc :authority)**.

Thứ tự đó đặc biệt quan trọng khi cấu hình Nginx làm web server hoặc reverse proxy: chọn sai virtual host có thể làm Nginx đưa request đến backend khác, phục vụ nhầm trang, trả chứng chỉ TLS không phù hợp hoặc áp dụng chính sách cache, giới hạn lưu lượng và kiểm soát truy cập sai phạm vi. Bài này thuộc chương **Virtual host** của module **NETWORK_PROXY_NGINX**; sau khi học, bạn có thể suy luận virtual host nào được chọn, phân biệt cách chọn chứng chỉ với cách chọn HTTP server block, và kiểm tra cấu hình bằng các thử nghiệm có thể lặp lại.

## 1. Tổng quan: ba mốc quyết định trong một kết nối

Xét hai website chia sẻ một Nginx:

~~~mermaid
sequenceDiagram
    participant C as Trình duyệt
    participant N as Nginx
    participant V as Virtual host
    participant A as Ứng dụng
    C->>N: TCP connect đến IP:443
    Note over N: 1. Chọn nhóm listen địa chỉ:443 và default_server
    C->>N: TLS ClientHello, SNI=shop.example.test
    Note over N: 2. Dùng SNI chọn ngữ cảnh TLS/chứng chỉ phù hợp
    N-->>C: TLS certificate và handshake
    C->>N: GET /api/orders, Host=shop.example.test
    Note over N: 3. Dùng tên HTTP chọn server block xử lý request
    N->>V: Chọn location /api/
    V->>A: proxy_pass đến backend
    A-->>V: HTTP response
    V-->>C: HTTP response qua TLS
~~~

Ba mốc có vai trò khác nhau:

| Mốc | Dữ liệu Nginx nhìn thấy | Quyết định | Không quyết định |
| --- | --- | --- | --- |
| **listen** | Địa chỉ IP và cổng **tại đầu nhận Nginx** | Nhóm server block có thể xử lý kết nối và virtual host mặc định cho nhóm đó | Tên miền HTTP hoặc API route |
| **TLS SNI** | Tên miền client gửi trong ClientHello của TLS, nếu có | Chọn ngữ cảnh TLS/chứng chỉ tương ứng trong nhóm listen | HTTP request sẽ có quyền truy cập dữ liệu nào |
| **HTTP Host / :authority** | Tên máy chủ trong request, sau khi kết nối/handshake đã diễn ra | Chọn virtual host để xử lý HTTP request; sau đó chọn location | Không thể thay ngược chứng chỉ đã trao trong handshake |

Đây là **các giai đoạn lựa chọn liên tiếp**, không phải ba cấu hình độc lập hoặc ba thứ được so điểm để chọn một. Khi chưa biết Host, Nginx đã phải dùng một server block mặc định. Khi chưa đọc được HTTP request trong kết nối HTTPS, nó đã cần hoàn tất TLS handshake.

## 2. Giai đoạn đầu: listen giới hạn tập virtual host có thể chọn

Chỉ thị **listen** khai báo địa chỉ và cổng mà một server block gắn với. Ví dụ:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
}

server {
    listen 8080;
    server_name shop.example.test;
}
~~~

Ba khối trên dùng cùng server_name nhưng thuộc **những cổng lắng nghe khác nhau**. Kết nối đến cổng 80 không tự động chuyển sang khối của cổng 443 chỉ vì tên miền giống nhau. Để chuyển HTTP sang HTTPS, phải cấu hình redirect hoặc có tầng khác làm nhiệm vụ đó.

Một điểm cần phân biệt:

- **Địa chỉ đích của kết nối** quyết định địa chỉ/cổng mà Nginx nhận dữ liệu, chẳng hạn 192.0.2.10:443 hoặc [::]:443. Địa chỉ đó có thể là IP máy Nginx sau một load balancer.
- **Tên miền** mà người dùng gõ được phân giải qua DNS và thường xuất hiện thêm trong TLS SNI và HTTP Host.
- **Tên miền không thay thế cho cổng**. Request đến 443 không chọn server block chỉ khai báo listen 8443.

Các cấu hình **listen 0.0.0.0:443**, **listen 192.0.2.10:443** và **listen [::]:443** có phạm vi địa chỉ khác nhau. Khi nhiều địa chỉ lắng nghe cùng tồn tại, Nginx dựa trên **địa chỉ cục bộ và cổng mà kết nối thực sự đi tới** để xác định nhóm cấu hình có thể áp dụng. IPv4 và IPv6 cần được xem xét riêng; không nên mặc định khai báo IPv4 đồng thời bao phủ IPv6.

### 2.1. default_server là mặc định của listen, không phải tên miền

Khi có nhiều server block trên cùng một địa chỉ/cổng, Nginx cần một server block mặc định cho các thời điểm chưa xác định được tên miền, hoặc không tìm thấy tên phù hợp.

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    root /srv/shop-ui;
}
~~~

Trong ví dụ, server block đầu là **default server của cổng 80**. Nếu nhận HTTP request tới một Host chưa khai báo ở cổng đó, Nginx có thể xử lý nó trong default server. Nếu không ghi **default_server**, server block xuất hiện đầu tiên trong cấu hình cho địa chỉ/cổng đó thường là mặc định.

Ba điều cần nhớ:

1. **default_server thuộc chỉ thị listen**, xét theo nhóm địa chỉ/cổng; không có một default_server toàn cục cho mọi cổng.
2. **server_name _** chỉ là một tên quy ước ít có khả năng xuất hiện ở request thực, **không phải ký tự wildcard đặc biệt của Nginx**. Khối trên trở thành mặc định vì **default_server**.
3. Một server block mặc định của cổng 80 không tự động là mặc định của cổng 443. Nếu cần xử lý Host lạ an toàn trên HTTPS, phải thiết kế default server riêng cho nhóm listen TLS tương ứng.

Có thể có một default server khác cho địa chỉ IPv4 cụ thể và một default server khác cho IPv6. Vì vậy, cùng tên miền nhưng request đi theo IPv4/IPv6 khác nhau có thể chạm hai cấu hình mặc định khác nhau nếu cấu hình không đồng nhất.

## 3. Giai đoạn TLS: SNI được gửi trước HTTP Host

Khi client kết nối bằng HTTPS trực tiếp tới Nginx, thứ tự thường là:

~~~text
1. Client mở TCP đến IP:443
2. Client gửi TLS ClientHello
       SNI = shop.example.test (nếu client hỗ trợ và gửi)
3. Nginx lựa chọn ngữ cảnh TLS, gửi chứng chỉ thích hợp
4. Client kiểm tra chứng chỉ và hoàn tất TLS handshake
5. Client mới gửi HTTP request chứa Host / :authority
~~~

**SNI** (*Server Name Indication*) là phần mở rộng trong TLS ClientHello cho biết tên máy chủ mà client muốn truy cập. Nó cho phép một địa chỉ/cổng HTTPS phục vụ nhiều tên miền với **các chứng chỉ khác nhau**.

Ví dụ:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/certs/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/default.key;
    return 404;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
    root /srv/shop-ui;
}

server {
    listen 443 ssl;
    server_name admin.example.test;
    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/admin.key;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
~~~

Trong ví dụ, **proxy_pass** được đặt trong **location /** của virtual host admin; nó sẽ chuyển các HTTP request đến backend quản trị cổng 9001. Các đường dẫn chứng chỉ là giả định và phải được thay theo môi trường thực tế.

Với **SNI=shop.example.test**, Nginx thường dùng chứng chỉ của shop. Với **SNI=admin.example.test**, Nginx thường dùng chứng chỉ của admin. Nếu client không gửi SNI hoặc SNI không khớp server_name nào trong nhóm listen, Nginx thường bắt đầu bằng **chứng chỉ/ngữ cảnh của default server**; một cấu hình chính sách có thể chủ động từ chối handshake.

### 3.1. Vì sao Host không thể sửa chứng chỉ sai?

Chứng chỉ TLS được lựa chọn và gửi **trước khi** Nginx đọc HTTP Host. Nếu client thực sự kết nối đến HTTPS cho **shop.example.test** nhưng server trả chứng chỉ chỉ hợp lệ cho **admin.example.test**, trình duyệt có thể dừng kết nối ở bước kiểm tra TLS, chưa gửi request HTTP nào.

Do đó, đổi **proxy_set_header Host** ở location hoặc sửa route ứng dụng không khắc phục được lỗi **chứng chỉ được chọn sai trong TLS handshake**. Cần kiểm tra nhóm listen, SNI, default TLS server và cấu hình ssl_certificate.

### 3.2. Một số tùy chọn TLS có hiệu lực trước khi chọn theo SNI

Không phải mọi chỉ thị TLS đều có thể thay đổi sau khi SNI được đọc. Chẳng hạn, **ssl_protocols** có thể được thư viện TLS xử lý trước khi Nginx áp dụng server block theo SNI; vì vậy nên đặt chính sách phiên bản TLS phù hợp ở **default server của địa chỉ/cổng TLS**. Không nên giả định rằng mọi tùy chọn SSL của virtual host đều có thể thay độc lập ở bất kỳ thời điểm nào.

SNI là thông tin định tuyến TLS do client khai báo, **không phải bằng chứng xác thực danh tính người dùng**. Trình duyệt kiểm tra chứng chỉ theo tên miền mà nó định truy cập; ứng dụng vẫn phải xác thực và phân quyền theo nghiệp vụ.

## 4. Giai đoạn HTTP: Host hoặc :authority chọn nơi xử lý request

Sau khi kết nối HTTP/HTTPS sẵn sàng, Nginx có thêm thông tin về **tên máy chủ trong request**.

Ví dụ HTTP/1.1:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

Trong HTTP/2, thông tin tên đích thường được biểu diễn qua pseudo-header **:authority** (cùng các pseudo-header như :scheme, :path). Đây là phần của HTTP request, khác với **SNI** ở TLS handshake. Trong trường hợp bình thường, trình duyệt gửi tên nhất quán với URL, nên SNI và Host/:authority cùng là **shop.example.test**.

Nginx sử dụng tên máy chủ HTTP để xác định server block xử lý request trong nhóm listen phù hợp, rồi mới áp dụng quy tắc **location**, **proxy_pass**, **root**, **limit_req**, **access_log**, v.v. Tên có thể đã được xác định sớm hơn nếu request line mang một URL tuyệt đối; với request dạng phổ biến **GET /path HTTP/1.1**, Host là nguồn chính.

Ví dụ:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
    location /api/ {
        proxy_pass http://127.0.0.1:8081;
    }
}

server {
    listen 80;
    server_name admin.example.test;
    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
~~~

Cả hai block đều nhận kết nối trên cổng 80. Nhưng:

- **Host: shop.example.test** đưa request tới server block shop; location /api/ chuyển request tới backend cổng 8081.
- **Host: admin.example.test** đưa request tới server block admin; location / chuyển tới backend cổng 9001.
- **Host: unknown.example.test** không khớp hai tên và được xử lý theo default server của nhóm listen, nếu request hợp lệ.

Nếu HTTP/1.0 request không có Host, Nginx có thể dùng tên máy chủ rỗng hoặc default server tùy cấu hình; HTTP/1.1 yêu cầu Host hợp lệ và một request thiếu Host có thể bị từ chối bằng 400 thay vì đi theo default. Không nên coi **Host vắng mặt** và **Host không khớp** là hai trường hợp luôn cho kết quả giống nhau.

### 4.1. Host là dữ liệu do client gửi

Một client có thể cố ý tạo HTTP request với Host không trùng DNS hoặc không trùng SNI. Điều này có nghĩa:

- **Host là tín hiệu chọn virtual host**, không phải bằng chứng người dùng sở hữu tên miền.
- Backend sinh redirect, liên kết khôi phục mật khẩu hoặc URL tuyệt đối từ Host phải có cơ chế kiểm soát tên miền hợp lệ.
- Virtual host mặc định nên có cách xử lý Host lạ rõ ràng, thay vì vô tình chuyển mọi request không nhận diện được đến backend quản trị.
- Xác thực và phân quyền ứng dụng không được phụ thuộc duy nhất vào việc request đã đi qua một server block.

Với HTTPS, **SNI và HTTP Host có thể khác nhau**. Một số trường hợp Nginx có thể chọn ngữ cảnh TLS từ SNI rồi chọn virtual host xử lý HTTP bằng Host; nhưng các hạn chế của giao thức, chính sách an toàn hoặc cấu hình có thể khiến request bị từ chối, chẳng hạn bằng 421 trong những tình huống nhất định. **Không nên suy ra Host có thể thay đổi chứng chỉ TLS đã gửi.**

## 5. Quy tắc ưu tiên của server_name

Khi Nginx đã xác định nhóm địa chỉ/cổng lắng nghe và cần so khớp tên máy chủ với nhiều server block, thứ tự ưu tiên thông dụng là:

1. **Tên chính xác (exact name)**, chẳng hạn shop.example.test.
2. **Wildcard bắt đầu bằng dấu sao**, ưu tiên mẫu có phần cố định dài nhất, chẳng hạn *.example.test.
3. **Wildcard kết thúc bằng dấu sao**, ưu tiên phần cố định dài nhất, chẳng hạn mail.*.
4. **Biểu thức chính quy (regex)**, lấy mẫu khớp **đầu tiên theo thứ tự khai báo** trong cấu hình.
5. Nếu không khớp tên nào, dùng **default server** của nhóm listen (trừ một số trường hợp request không hợp lệ bị từ chối sớm).

Ví dụ các kiểu tên:

~~~nginx
# Cấu hình minh họa các dạng server_name:
server_name shop.example.test;
server_name *.example.test;
server_name mail.*;
server_name ~^tenant[0-9]+\.example\.test$;
~~~

Các chỉ thị server_name trên chỉ nhằm minh họa cú pháp ở **những server block khác nhau**, không phải gợi ý đặt cả bốn dòng cạnh nhau trong một block.

| HTTP Host | Khớp với | Giải thích |
| --- | --- | --- |
| shop.example.test | shop.example.test | Exact có ưu tiên cao |
| docs.example.test | *.example.test | Khớp wildcard tiền tố sao |
| mail.internal | mail.* | Khớp wildcard hậu tố sao |
| tenant42.example.test | *.example.test nếu đồng thời khai báo | Wildcard có ưu tiên trước regex, dù regex tenant cũng khớp |
| unknown.invalid | default_server | Không khớp bất kỳ tên nào |

Các tên chính xác và wildcard bình thường không phân biệt chữ hoa/chữ thường. Có cú pháp đặc biệt **server_name .example.test** khớp cả **example.test** và những tên con tương ứng; nó khác với **\*.example.test** vốn không thay thế cho tên gốc example.test. Khi dùng regex server_name, cần hiểu thứ tự khai báo và cách viết biểu thức chính quy, tránh dùng regex cho trường hợp exact/wildcard đã đáp ứng.

**Đừng nhầm:** quy tắc ưu tiên **server_name** chỉ giúp chọn server block. Sau khi vào block đó, Nginx mới dùng quy tắc ưu tiên **location** để xử lý đường dẫn như /api/, /static/ hoặc /. Hai bước không hoán đổi cho nhau.

## 6. Ví dụ HTTP thực hành trên cổng 8080

Ví dụ sau có thể dùng trong một môi trường thử nghiệm Nginx đã cài đặt, với các khối server đặt trong ngữ cảnh **http** hoặc file được include vào ngữ cảnh đó. Mục tiêu là **quan sát việc Host chọn virtual host** mà chưa cần cấu hình chứng chỉ.

~~~nginx
# Trong http { ... }, dùng port 8080 để dễ thử cục bộ.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=default\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name shop.example.test;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=shop\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name admin.example.test;

    location = /whoami {
        default_type text/plain;
        return 200 "virtual-host=admin\n";
    }
}
~~~

Lưu đoạn cấu hình vào file lab được Nginx include, sau đó kiểm tra và reload theo cách quản lý dịch vụ của môi trường:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Tiếp theo gọi các request đến **cùng một IP:port** nhưng thay header Host:

~~~bash
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: admin.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: unknown.example.test' http://127.0.0.1:8080/whoami
~~~

Kết quả thân response tương ứng:

~~~text
Host: shop.example.test     -> virtual-host=shop
Host: admin.example.test    -> virtual-host=admin
Host: unknown.example.test  -> virtual-host=default
~~~

Chỉ thay header Host đã khiến Nginx chọn các server block khác nhau **mà không hề thay địa chỉ IP hoặc cổng**. Kết quả này phản ánh việc chọn virtual host của HTTP; nó chưa kiểm tra cơ chế chọn chứng chỉ qua SNI vì kết nối đang dùng HTTP thuần.

Để kiểm tra một tên không phân biệt hoa/thường, thử thêm:

~~~bash
curl -i -H 'Host: SHOP.EXAMPLE.TEST' http://127.0.0.1:8080/whoami
~~~

Nếu truy cập cổng 8081 mà không có listen tương ứng, Nginx sẽ không tự chuyển đến cấu hình 8080 chỉ vì Host đúng. Client có thể gặp từ chối kết nối hoặc một dịch vụ khác trên 8081 nếu cổng đó do tiến trình khác sử dụng.

## 7. Ví dụ HTTPS: SNI chọn chứng chỉ, Host chọn HTTP site

Giả sử Nginx có hai virtual host HTTPS. Ví dụ đầy đủ sau thuộc ngữ cảnh **http** và giả định có các file chứng chỉ, khóa và backend thực tế đúng đường dẫn. Các tên miền **.example.test**, IP **127.0.0.1** và đường dẫn đều là dữ liệu minh họa.

~~~nginx
upstream shop_api {
    server 127.0.0.1:9000;
}

# Default HTTPS cho Host/SNI không nhận diện.
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/certs/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/default.key;
    return 404;
}

# Website bán hàng.
server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;

    location /assets/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}

# Trang quản trị đi tới backend riêng.
server {
    listen 443 ssl;
    server_name admin.example.test;
    ssl_certificate     /etc/nginx/certs/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/admin.key;

    location / {
        proxy_pass http://127.0.0.1:9001;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Khi người dùng mở **https://shop.example.test/api/products**, nếu tên miền trỏ về IP máy Nginx và client sử dụng SNI bình thường:

1. Kết nối tới IP:443 đi vào nhóm **listen 443 ssl**.
2. ClientHello có **SNI=shop.example.test** nên Nginx có thể gửi chứng chỉ shop.
3. Sau TLS handshake, request có **Host=shop.example.test** và vào server block shop.
4. Location **/api/** đưa request đến **shop_api** trên cổng 9000.
5. Backend tạo response; Nginx trả response về client qua kết nối HTTPS.

Với **https://admin.example.test/**, cả SNI và Host hướng tới admin, nên backend quản trị ở cổng 9001 nhận request. Tuy nhiên, bảo vệ admin bằng server_name **chưa phải là cơ chế xác thực hoặc phân quyền**: backend vẫn phải xác thực, kiểm soát session, phân quyền và có thể kết hợp hạn chế IP, VPN hoặc các lớp bảo vệ khác.

### 7.1. Những gì cấu hình HTTPS phải bảo đảm

- Mỗi tên miền phải có chứng chỉ được client tin cậy và phù hợp danh sách SAN/tên miền truy cập.
- Các chứng chỉ phải được Nginx đọc được từ đường dẫn đã cấu hình; khóa riêng cần quyền bảo vệ phù hợp.
- Nếu có IPv6, phải xác định rõ các listen IPv6 và default server của IPv6.
- Nếu có proxy/CDN phía trước và TLS kết thúc tại đó, Nginx có thể nhận **HTTP nội bộ** thay vì trực tiếp nhận TLS từ trình duyệt; cần điều chỉnh sơ đồ và header chuyển tiếp theo kiến trúc thật.
- Nginx có thể chuyển tiếp tới backend bằng HTTP hoặc HTTPS riêng biệt. **TLS của client → Nginx không tự mã hóa Nginx → backend**.

## 8. Các trường hợp dễ nhầm giữa SNI và Host

### 8.1. SNI và Host thống nhất

~~~text
Kết nối: 203.0.113.10:443
SNI:     shop.example.test
Host:    shop.example.test
TLS:     Chứng chỉ shop
HTTP:    Virtual host shop
~~~

Đây là luồng bình thường đối với trình duyệt truy cập URL **https://shop.example.test/** khi Nginx trực tiếp xử lý TLS.

### 8.2. Không có SNI nhưng Host hợp lệ

~~~text
Kết nối: 203.0.113.10:443
SNI:     (không gửi)
Host:    shop.example.test
TLS:     Trước tiên dùng default TLS server/chứng chỉ
HTTP:    Nếu handshake thành công, Host có thể chọn site shop
~~~

Client có thể nhận chứng chỉ mặc định không khớp **shop.example.test** và từ chối kết nối **trước khi gửi Host**. Dù HTTP routing có thể phân biệt Host sau handshake, nó không thể sửa chứng chỉ đã chọn ở giai đoạn TLS.

### 8.3. SNI là shop nhưng Host là admin

~~~text
Kết nối: 203.0.113.10:443
SNI:     shop.example.test
Host:    admin.example.test
TLS:     Handshake dựa trên tên shop
HTTP:    Request yêu cầu tên admin; kết quả phụ thuộc kiểm tra
         và chính sách xử lý virtual host trong Nginx
~~~

SNI có thể đã chọn chứng chỉ shop nhưng Host yêu cầu xử lý HTTP trong virtual host admin. Đây là **hai thông tin thuộc hai tầng giao thức**. Một triển khai có thể xử lý tên HTTP được yêu cầu, hoặc từ chối do chính sách/giới hạn, ví dụ phản hồi **421 Misdirected Request** trong những tình huống phù hợp. Không xem việc cùng dùng một IP là lý do để bỏ qua kiểm tra quyền của backend quản trị.

### 8.4. Host đúng nhưng địa chỉ/cổng listen sai

~~~text
Nginx chỉ khai báo shop ở listen 443 ssl
Client gửi HTTP Host: shop.example.test đến cổng 8080
~~~

Host không thể kéo request từ cổng 8080 sang cổng 443. Nếu một default server trên cổng 8080 đang nhận request, nó có thể xử lý request như Host lạ trong **nhóm 8080**. Nếu không có listener, client gặp lỗi kết nối.

### 8.5. IPv4 và IPv6 không đồng nhất

DNS có bản ghi A và AAAA nhưng Nginx chỉ được cấu hình virtual host trên IPv4. Một số client truy cập bằng IPv6 có thể không kết nối được hoặc rơi vào cấu hình khác với IPv4. Khi thấy “cùng URL nhưng thiết bị này vào đúng site, thiết bị khác vào sai”, cần kiểm tra địa chỉ kết nối thực tế, bản ghi DNS và nhóm listen IPv4/IPv6.

## 9. Kiểm thử riêng từng giai đoạn với công cụ dòng lệnh

### 9.1. Xem cấu hình Nginx đang được chuẩn bị nạp

~~~bash
sudo nginx -t

# In cấu hình (gồm các file được include) để đối chiếu server block.
# Chú ý đầu ra có thể chứa dữ liệu cấu hình nhạy cảm.
sudo nginx -T
~~~

Khi thay đổi cấu hình, chạy **nginx -t**, sau đó **reload** bằng trình quản lý phù hợp và thử request mới. Lệnh **nginx -t** chỉ xác nhận những điều Nginx kiểm tra được trước khi chạy; nó không chứng minh DNS, chứng chỉ phía client, backend hoặc URL nghiệp vụ đều hoạt động đúng.

### 9.2. Thử Host qua HTTP

~~~bash
curl -i -H 'Host: shop.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: admin.example.test' http://127.0.0.1:8080/whoami
curl -i -H 'Host: unknown.example.test' http://127.0.0.1:8080/whoami
~~~

Đây là phép thử **HTTP Host matching**, không kiểm thử chứng chỉ và SNI.

### 9.3. Thử TLS SNI độc lập với HTTP

Nếu OpenSSL trên máy có các tùy chọn tương ứng:

~~~bash
# Xem handshake/chứng chỉ khi gửi tên SNI cụ thể.
openssl s_client -connect 127.0.0.1:443 -servername shop.example.test -showcerts

# Thử không gửi SNI; hỗ trợ tùy phiên bản OpenSSL.
openssl s_client -connect 127.0.0.1:443 -noservername -showcerts
~~~

So sánh tên/SAN, chuỗi chứng chỉ và kết quả handshake. Lệnh **s_client** hỗ trợ quan sát dữ liệu TLS nhưng không tự thay thế cho việc xác minh chính sách tin cậy chứng chỉ của trình duyệt nếu chưa yêu cầu nó kiểm tra theo tên miền và CA phù hợp.

### 9.4. Thử HTTPS tới một IP cụ thể nhưng giữ SNI và Host đúng

~~~bash
# Giả định tên miền có chứng chỉ hợp lệ và Nginx nghe trên 127.0.0.1:443.
curl -v --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/
~~~

Tùy chọn **--resolve** cho curl dùng địa chỉ được chỉ định để kết nối, **nhưng vẫn giữ hostname trong URL** để gửi Host/SNI đúng và kiểm tra tên chứng chỉ. Đây là cách kiểm tra một Nginx cụ thể trước khi cập nhật DNS. Nếu chứng chỉ chưa được CA máy tin cậy hoặc không khớp tên, curl sẽ báo lỗi TLS; cần cấu hình trust phù hợp, không kết luận chọn virtual host sai chỉ vì chứng chỉ tự ký chưa được trust.

Để chủ động quan sát hai tên khác nhau giữa SNI và Host trong môi trường lab, có thể gửi:

~~~bash
curl -v --resolve shop.example.test:443:127.0.0.1 \
  -H 'Host: admin.example.test' \
  https://shop.example.test/
~~~

Trong ví dụ này, hostname của URL thường điều khiển **SNI=shop.example.test**, còn header yêu cầu **Host=admin.example.test**. Kết quả phụ thuộc cấu hình, có thể là phản hồi của server xử lý HTTP hoặc một mã từ chối. Không dùng cách này để kiểm thử quyền truy cập bằng cách bỏ qua cơ chế xác thực; nó chỉ giúp phân biệt hai lớp chọn tên.

## 10. Dùng log để truy vết tên được nhìn thấy ở từng tầng

Khi gặp lỗi chọn virtual host, Nginx có các biến hữu ích:

| Biến | Dữ liệu thể hiện |
| --- | --- |
| **$server_addr** và **$server_port** | Địa chỉ/cổng cục bộ của Nginx nhận request |
| **$ssl_server_name** | Tên client gửi qua TLS SNI, có thể rỗng nếu không dùng SNI |
| **$http_host** | Giá trị header Host thô của HTTP/1.x khi có |
| **$host** | Tên host Nginx đã chuẩn hóa/lựa chọn từ request, có cơ chế fallback; không hoàn toàn giống $http_host |
| **$server_name** | Tên server được khai báo trong block đang xử lý request |
| **$status** | Mã phản hồi do Nginx gửi về client |
| **$upstream_addr** | Địa chỉ backend được thử gọi; rỗng nếu request không đi upstream |

Ví dụ định dạng log đặt trong **http**:

~~~nginx
log_format vhost_debug
    'addr=$server_addr:$server_port '
    'sni="$ssl_server_name" '
    'http_host="$http_host" host="$host" '
    'selected="$server_name" '
    'status=$status upstream="$upstream_addr" '
    'request="$request"';

access_log /var/log/nginx/vhosts-debug.log vhost_debug;
~~~

Nếu response của trang quản trị xuất hiện khi client yêu cầu shop, dùng log để so sánh:

1. Request đến **địa chỉ/cổng** nào?
2. Tên **SNI** là gì và chứng chỉ được trao có phù hợp không?
3. **Host** hoặc **:authority** thể hiện tên nào?
4. **$server_name** cho thấy server block nào xử lý request?
5. **$upstream_addr** có phải backend dự kiến?

Không nên log bừa thông tin nhạy cảm như cookie, Authorization hoặc body yêu cầu. Log chỉ là công cụ quan sát; thông tin Host/SNI do client gửi có thể bị giả mạo nên không dùng đơn độc như bằng chứng nhận dạng.

## 11. Các lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Khả năng | Cách kiểm tra |
| --- | --- | --- |
| Trình duyệt báo **chứng chỉ sai tên miền** | SNI vắng mặt/không khớp; default TLS server/chứng chỉ sai; client kết nối sai IP | Dùng OpenSSL s_client, xem listen 443 và các ssl_certificate |
| HTTPS hợp lệ nhưng ra **website mặc định** | Host không khớp server_name; request đến địa chỉ/cổng khác; default_server không đúng dự tính | Kiểm tra Host, log $server_name và listen của block |
| Truy cập qua HTTP đúng, HTTPS sai | Hai nhóm listen 80 và 443 được khai báo khác nhau | So sánh cả hai cấu hình virtual host và default riêng |
| Chỉ thiết bị dùng IPv6 bị sai site | Thiếu listen [::]:443 hoặc có default server IPv6 khác | Kiểm tra DNS AAAA, đích kết nối và IPv6 listen |
| Tên miền mới bị **404** dù backend khỏe | Host chưa khớp virtual host, hoặc location trong block đúng không khớp đường dẫn | Kiểm tra $server_name trước, sau đó location/proxy_pass và log backend |
| Thêm server_name mà Nginx cảnh báo **conflicting server name ... ignored** | Khai báo trùng tên trong cùng nhóm listen | Đọc nginx -t/nginx -T, xác định block trùng và cấu hình thực sự được dùng |
| IP trực tiếp cũng vào trang quản trị | Admin đang là default server hoặc fallback định tuyến quá rộng | Tách default_server an toàn, xác thực/giới hạn quyền ở nhiều tầng |
| 421 hoặc từ chối khi SNI khác Host | Policy hoặc hạn chế dùng chung kết nối TLS cho các tên khác nhau | Đối chiếu SNI, Host, chứng chỉ và log |
| Chứng chỉ đúng nhưng API trả 502 | TLS/vhost có thể đã đúng; proxy_pass hoặc backend lỗi | Kiểm tra location, upstream_addr, error log, backend health |

**Thứ tự chẩn đoán hữu ích:** xác nhận địa chỉ/cổng trước, quan sát TLS SNI và chứng chỉ tiếp theo, sau đó xem HTTP Host/server_name, cuối cùng mới đến location, upstream và backend. Nếu bắt đầu sửa code ứng dụng khi request còn chưa vào đúng virtual host, việc điều tra sẽ kéo dài mà không giải quyết đúng nguyên nhân.

## 12. Thiết kế default virtual host và giới hạn niềm tin

Một Nginx đứng ở biên có thể nhận rất nhiều tên miền hoặc Host giả mạo, không chỉ các tên được tổ chức sử dụng. Vì vậy:

- Khai báo rõ **default_server** cho những địa chỉ/cổng cần kiểm soát, nhất là HTTP 80 và HTTPS 443. Với HTTPS, xác định cách xử lý chứng chỉ mặc định hoặc chính sách từ chối handshake.
- Đừng dùng **server_name _** rồi hiểu nhầm đó là lệnh “bắt tất cả tên”: chính **default_server** điều khiển trường hợp không khớp.
- Tránh để backend quản trị thành default hoặc nhận mọi Host lạ.
- Khi redirect HTTP → HTTPS, hạn chế phản chiếu nguyên giá trị Host do client khai báo vào Location của redirect nếu hệ thống không có quy tắc hostname hợp lệ. Có thể chuyển tới tên miền chuẩn đã xác định.
- Đảm bảo backend kiểm tra danh tính/quyền truy cập; **virtual host không phải cơ chế xác thực**.
- Nếu đi qua CDN/LB, xác định điểm TLS termination thật sự và cấu hình chuyển tiếp Host, X-Forwarded-Proto cùng danh sách proxy đáng tin cậy. Không mặc định Nginx có thể đọc được SNI mà client đã gửi tới CDN nếu TLS kết thúc tại CDN.

### Ví dụ HTTP redirect tới hostname chuẩn

~~~nginx
server {
    listen 80 default_server;
    server_name _;
    return 404;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}
~~~

Cấu hình này chỉ chuyển hướng request HTTP thuộc virtual host shop tới tên chuẩn. Default server xử lý Host khác bằng 404 thay vì tạo redirect dựa trên Host không được kiểm soát. Nếu tổ chức thực sự có nhiều alias cần redirect, khai báo và kiểm soát các alias đó theo nhu cầu.

## 13. Bài tập vận dụng

### Tình huống A — Cùng IP, khác tên miền

Một Nginx có ba server block **listen 443 ssl**: default, shop và admin. Client kết nối tới đúng IP:443, SNI=shop.example.test, Host=shop.example.test.

Hãy mô tả thứ tự lựa chọn của Nginx từ TCP đến TLS, HTTP server block và location. Xác định vì sao cần cả **server_name** và **ssl_certificate** riêng, thay vì chỉ dùng một location dựa vào URI.

### Tình huống B — HTTPS báo chứng chỉ không khớp

**shop.example.test** trỏ đúng IP và Nginx có server_name shop, nhưng một client cũ không gửi SNI. Sau TLS handshake, client báo certificate name mismatch trước khi nhìn thấy HTML.

Hãy giải thích vì sao thêm header Host: shop.example.test **không khắc phục được** lỗi. Chỉ ra thành phần cần kiểm tra trước: default TLS server/chứng chỉ, hỗ trợ SNI của client và khả năng phục vụ nhiều tên trên cùng listen.

### Tình huống C — Cổng khác nhau

Nginx có server block cho **admin.example.test** trên 443 và một server mặc định trên 8080. Client gửi Host: admin.example.test đến 8080.

Hãy dự đoán block nào có thể xử lý request và giải thích vì sao Host không vượt qua ranh giới listen địa chỉ/cổng.

### Tình huống D — SNI khác Host

Client kết nối HTTPS tới IP của Nginx với **SNI=shop.example.test**, nhưng sau handshake gửi **Host=admin.example.test**. Hãy phân biệt chứng chỉ đã được trao và tên dùng để xử lý HTTP. Vì sao không được coi trường hợp này là chứng minh client có quyền truy cập admin?

### Tình huống E — Tên chính xác, wildcard và regex

Trong cùng nhóm listen có các tên **shop.example.test**, **\*.example.test** và regex **~^tenant[0-9]+\.example\.test$**.

Hãy xác định lựa chọn ưu tiên của các Host **shop.example.test**, **tenant42.example.test**, **other.example.test**, **unknown.invalid**. Nếu cần để các tenant đi vào một handler chuyên biệt thay vì wildcard, hãy giải thích tại sao thứ tự ưu tiên server_name là yếu tố thiết kế phải tính trước.

### Câu hỏi tự kiểm tra

1. Khi kết nối tới IP:443, Nginx biết **listen** trước hay **Host** trước?
2. SNI thuộc lớp TLS hay HTTP? Nó được gửi ở giai đoạn nào?
3. Vì sao không thể dùng HTTP Host để sửa chứng chỉ TLS đã được lựa chọn?
4. **default_server** có phạm vi toàn bộ Nginx hay chỉ một nhóm địa chỉ/cổng?
5. **server_name _** có tác dụng wildcard đặc biệt không?
6. Với HTTP/2, pseudo-header nào thường mang tên authority của request?
7. Nếu Host chính xác và wildcard cùng khớp, loại nào ưu tiên?
8. Vì sao hai bản ghi DNS A và AAAA có thể dẫn tới kết quả virtual host khác nhau?
9. Lệnh curl nào giúp kết nối tới một IP xác định nhưng vẫn giữ tên miền cho SNI và kiểm tra chứng chỉ?
10. Khi request vào sai ứng dụng, nên so sánh biến log nào trước khi điều tra lỗi backend?

Quy trình suy luận khi gặp request bất kỳ là: **địa chỉ/cổng listen xác định nhóm server có thể nhận kết nối; TLS SNI giúp chọn ngữ cảnh TLS và chứng chỉ trước khi HTTP bắt đầu; tên HTTP Host/:authority xác định virtual host xử lý request; cuối cùng location và upstream quyết định cách phục vụ hoặc chuyển tới ứng dụng**. Phân biệt các lớp này giúp cấu hình Nginx đúng cho nhiều tên miền, TLS/HTTPS, reverse proxy và chẩn đoán sự cố một cách có hệ thống.
