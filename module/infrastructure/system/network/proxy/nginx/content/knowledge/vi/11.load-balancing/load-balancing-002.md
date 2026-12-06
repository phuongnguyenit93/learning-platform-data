# Round robin và cấu hình trọng số weight

Khi một ứng dụng có nhiều instance, Nginx có thể đóng vai trò **reverse proxy** đứng trước các backend và chọn nơi gửi từng request. Ví dụ, ba máy API cùng cung cấp các route **/api/products** và **/api/orders**, nhưng có năng lực xử lý khác nhau. Thay vì buộc client biết từng IP nội bộ, Nginx nhận request tại một virtual host rồi phân phối tới các máy trong một nhóm **upstream**.

Hai khái niệm cơ bản của cân bằng tải là **round robin** (lần lượt phân phối các request) và **weight** (điều chỉnh tỷ lệ chọn mỗi backend). Trong Nginx, round robin là phương pháp mặc định của một nhóm upstream HTTP khi không chỉ định thuật toán khác. Nếu thêm trọng số cho từng server, Nginx thực hiện dạng **weighted round robin** để các server có weight cao hơn được lựa chọn nhiều lần hơn theo tỷ lệ tương đối.

Bài thuộc chương **Cân bằng tải** của module **NETWORK_PROXY_NGINX**. Người học sẽ hiểu cách Nginx kết hợp **virtual host, location, upstream, proxy_pass**, kiểm thử tỷ lệ request, quan sát lỗi backend và vận hành cùng TLS/HTTPS, cache, WebSocket, gRPC, logging, giới hạn lưu lượng và độ tin cậy. Đây là bài về **quy tắc lựa chọn backend**, không phải cam kết mọi backend sẽ có CPU hoặc độ trễ giống nhau.

## 1. Cân bằng tải request qua upstream là gì?

Giả sử một ứng dụng API có ba instance triển khai cùng phiên bản:

~~~mermaid
flowchart LR
    C["Client<br/>https://shop.example.test/api/orders"] --> N["Nginx reverse proxy<br/>server + location"]
    N --> U{"upstream api_pool<br/>weighted round robin"}
    U --> A["Backend A<br/>10.0.1.11:8080"]
    U --> B["Backend B<br/>10.0.1.12:8080"]
    U --> D["Backend C<br/>10.0.1.13:8080"]
    A --> DB[("Kho dữ liệu dùng chung")]
    B --> DB
    D --> DB
~~~

Với mỗi request được chuyển lên upstream, Nginx chọn một server phù hợp trong nhóm. Client vẫn truy cập **một hostname công khai**; backend có thể được thêm, giảm hoặc thay thế mà không đổi URL client.

Các bước điển hình:

1. Client kết nối tới địa chỉ/cổng Nginx, chẳng hạn **443**; Nginx xử lý TLS nếu trực tiếp nhận HTTPS.
2. Nginx chọn **server block** theo listen, SNI/Host thích hợp.
3. Nginx chọn **location**, ví dụ **/api/**.
4. **proxy_pass http://api_pool** xác định nhóm upstream.
5. Bộ chọn round robin/weight chọn một backend đủ điều kiện; Nginx gửi HTTP request tới đó.
6. Backend xử lý và trả response qua Nginx cho client.

Lựa chọn server trong upstream **không thay thế** việc định tuyến theo virtual host/location. Cùng một Nginx có thể dùng upstream **api_pool** cho /api/ và upstream **admin_pool** cho /admin/; round robin chỉ chọn trong nhóm được location chỉ định.

### 1.1. Chọn theo request không đồng nghĩa chia đều byte, thời gian hay CPU

Một request GET /health có thể mất vài mili giây, trong khi POST /reports/export có thể giữ kết nối hàng chục giây và tiêu tốn CPU. Nếu một backend nhận 50 request nhẹ còn backend khác nhận 50 request nặng, số request bằng nhau **không bảo đảm tải thật bằng nhau**.

Ngược lại, một request được proxy tới backend A không có nghĩa Nginx phải tạo một TCP connection mới cho mỗi lần chọn A: Nginx có thể tái sử dụng kết nối upstream khi được cấu hình phù hợp. Round robin mô tả **phân phối request**, không trực tiếp mô tả lịch sử kết nối TCP.

## 2. Round robin mặc định: mỗi backend có weight bằng nhau

Cấu hình cơ bản đặt **upstream trong ngữ cảnh http**:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
    server 10.0.1.13:8080;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
    }
}
~~~

Không có **least_conn**, **ip_hash**, **hash** hoặc thuật toán khác ở đầu upstream, nên Nginx dùng **weighted round robin mặc định**; khi ba server không ghi weight, mỗi server có **weight=1**.

Với ba backend khỏe mạnh, các request tương tự nhau và không có retry hay can thiệp khác, ta kỳ vọng số request được lựa chọn về lâu dài có tỷ lệ xấp xỉ:

~~~text
Backend A : Backend B : Backend C = 1 : 1 : 1

Tổng 300 request hợp lệ
  A ≈ 100
  B ≈ 100
  C ≈ 100
~~~

Để học thuật toán, có thể **hình dung** một chu kỳ minh họa **A → B → C → A → B → C**. Trong vận hành thật, không nên coi đây là thứ tự cam kết của các response hoặc thứ tự request mà từng worker Nginx nhìn thấy. Nhiều worker, request đồng thời, backend lỗi, retry, connection pooling và thay đổi cấu hình có thể khiến kết quả quan sát khác một chuỗi lý tưởng.

### 2.1. Nếu backend không tương đương?

Giả sử A có tài nguyên gấp khoảng ba lần B hoặc C. Phân phối 1:1:1 có thể làm B và C quá tải trong khi A còn công suất. Đây là tình huống thích hợp để xét **weight**, sau khi đo năng lực thực tế thay vì chỉ dựa vào số nhân CPU.

## 3. Cú pháp weight và tỷ lệ phân phối tương đối

Trong một **upstream**, chỉ thị server có thể nhận tham số **weight=N**:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 weight=1;
}
~~~

Tổng trọng số là **3 + 1 + 1 = 5**, vì vậy tỷ trọng mục tiêu cho các server đang đủ điều kiện là:

~~~text
A: 3/5 = 60%
B: 1/5 = 20%
C: 1/5 = 20%
~~~

**Weight là tỷ lệ tương đối, không phải phần trăm tuyệt đối.** Nếu thay cả ba weight từ **3:1:1** sang **6:2:2**, tỷ lệ mục tiêu vẫn là **60%:20%:20%**. Tăng weight của A lên 6 mà không thay B/C sẽ đổi tỷ lệ thành **6:1:1**, tức A nhận khoảng **75%** lượng chọn trong điều kiện bình thường.

| Weight A:B:C | Tổng weight | Tỷ lệ mục tiêu A | B | C |
| --- | ---: | ---: | ---: | ---: |
| 1:1:1 | 3 | 33,3% | 33,3% | 33,3% |
| 2:1:1 | 4 | 50% | 25% | 25% |
| 3:1:1 | 5 | 60% | 20% | 20% |
| 5:3:2 | 10 | 50% | 30% | 20% |
| 6:2:2 | 10 | 60% | 20% | 20% |

Tham số **weight** mặc định là **1** khi không ghi, và được cấu hình bằng một giá trị số nguyên dương phù hợp. Nên chọn các số vừa đủ biểu đạt tỷ lệ, không tăng các số thật lớn chỉ để tạo ấn tượng về công suất.

### 3.1. Weight không phải những gì?

Weight **không** có nghĩa:

- A có thể nhận tối đa ba request cùng lúc trong khi B chỉ một.
- A xử lý nhanh gấp ba lần hoặc có latency bằng một phần ba B.
- Nginx tự phát hiện A có nhiều RAM hơn nên tăng weight.
- A luôn nhận đúng 60 request trong **mọi** nhóm 100 request.
- Sau khi backend trả lỗi, Nginx vẫn phải tuân tỷ lệ cứng 60:20:20.

Nó chỉ là **tham số ảnh hưởng tần suất lựa chọn backend** trong thuật toán. Muốn kiểm soát số kết nối, độ trễ, trạng thái sống/chết hoặc tải động, cần thêm cơ chế phù hợp và đo bằng số liệu vận hành.

## 4. Weighted round robin hoạt động trực quan ra sao?

Với hai backend **A weight=3** và **B weight=1**, hãy hình dung mỗi bốn lần chọn hợp lệ, A có khoảng ba “phần” và B một “phần”:

~~~text
Đích kỳ vọng trong một nhóm 4 lựa chọn:
    A, A, B, A
Số lần được chọn:
    A = 3
    B = 1
~~~

Một chuỗi khác như **A, B, A, A** vẫn có cùng tỷ lệ. Thứ tự cụ thể không phải giao diện API công khai mà người học nên phụ thuộc.

Với **A:B:C = 3:1:1**, một chuỗi minh họa cân bằng tương đối:

~~~text
A → B → A → C → A

Một nhóm 5 lượt: A=3, B=1, C=1
~~~

Nginx dùng cơ chế weighted round robin để phân bố các lựa chọn theo trọng số, giảm hiện tượng dồn mọi lượt của cùng một backend vào một đoạn dài so với việc chỉ nhân bản tên server thành danh sách. Không cần ghi nhớ chính xác thứ tự để cấu hình đúng; quan trọng là **tỷ số**, **điều kiện backend được phép chọn**, và **không bảo đảm tỷ lệ tuyệt đối trong cửa sổ đo ngắn**.

### 4.1. Tính tỷ lệ theo số request

Giả sử:

~~~text
Backend A: weight 5
Backend B: weight 3
Backend C: weight 2
Tổng weight: 10
~~~

Trên 1.000 request có tính chất tương tự, mục tiêu danh nghĩa:

~~~text
N_A ≈ 1.000 × 5/10 = 500 request
N_B ≈ 1.000 × 3/10 = 300 request
N_C ≈ 1.000 × 2/10 = 200 request
~~~

Đây là **giá trị dự kiến của phân phối lựa chọn**, không phải số response thành công, số kết nối đang mở hay thời gian CPU. Với số request rất ít, hiệu ứng thứ tự, nhiều worker và trạng thái backend có thể khiến số liệu khác tỷ lệ mục tiêu.

## 5. Cấu hình thực tế: virtual host → location → upstream có trọng số

Ví dụ một Nginx nhận HTTPS và chuyển request tới ba API instance qua HTTP nội bộ:

~~~nginx
# Khai báo ở ngữ cảnh http.
upstream api_pool {
    server 10.0.1.11:8080 weight=5;
    server 10.0.1.12:8080 weight=3;
    server 10.0.1.13:8080 weight=2;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location ^~ /api/ {
        # Backend được thiết kế nhận cùng prefix /api/.
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        # Ví dụ Nginx là proxy biên; không tin XFF tự khai từ client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";
        proxy_set_header Forwarded "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

**Phân tích từng lớp:**

1. **listen 443 ssl** và **server_name** định vị virtual host nhận traffic công khai.
2. **location ^~ /api/** chọn nhánh API; với cấu trúc phù hợp, modifier ^~ tránh regex tệp tĩnh chiếm URI của API khi đây là prefix dài nhất.
3. **proxy_pass http://api_pool** xác định nhóm backend, và không có phần URI nên thường bảo toàn đường dẫn /api/... trong điều kiện không rewrite.
4. Các **server ... weight=5/3/2** điều khiển tỷ lệ chọn backend, không đổi path hoặc header.
5. **keepalive 32** là cấu hình pool kết nối idle tới upstream trong từng worker theo cơ chế của Nginx; nó không có nghĩa chỉ cho phép tối đa 32 request hoặc 32 kết nối đang hoạt động cho cả upstream.
6. Các **proxy_set_header** chuyển ngữ cảnh HTTP. Ví dụ giả định Nginx trực tiếp nhận kết nối công khai, nên ghi đè X-Forwarded-For bằng IP peer quan sát được; khi đứng sau CDN/LB cần cấu hình realip và nguồn proxy đáng tin cậy, không lấy mù quáng địa chỉ do client khai.

Đường dẫn chứng chỉ và địa chỉ backend chỉ là minh họa. Cần thay bằng cấu hình của môi trường, bảo đảm backend không thể bị truy cập trái phép từ internet và chạy **nginx -t** trước khi reload.

### 5.1. Dấu slash của proxy_pass không phải tham số load balancing

Hai cách sau có **quy tắc URI khác nhau**, dù đều dùng cùng upstream có trọng số:

~~~nginx
# Chọn một trong hai phiên bản sau cho cùng location.
# Giữ /api/orders phía backend:
location /api/ {
    proxy_pass http://api_pool;
}

# Bỏ /api/ rồi chuyển /orders phía backend:
location /api/ {
    proxy_pass http://api_pool/;
}
~~~

Đây là **hai phiên bản thay thế**, không được khai báo trùng location trong cùng server. Weight không sửa lỗi thiếu route do một dấu slash cuối proxy_pass; nếu backend trả 404 trên mọi instance, cần kiểm tra URI backend nhận trước khi điều chỉnh tỷ lệ chọn.

## 6. Lab tự chứa: ba backend echo và một reverse proxy

Để quan sát weight mà không cần viết ứng dụng backend riêng, ta dùng **bốn server block Nginx trên localhost**:

- Cổng **19081** mô phỏng backend A.
- Cổng **19082** mô phỏng backend B.
- Cổng **19083** mô phỏng backend C.
- Cổng **18088** làm reverse proxy tới nhóm upstream có weight **3:1:1**.

Mỗi backend giả lập trả một nhãn khác nhau, nên dễ nhìn thấy Nginx đã chọn ai. Ví dụ dưới đây đặt trực tiếp trong **ngữ cảnh http** hoặc một file được include vào http; không tạo một khối http lồng thêm nếu file đã được include ở đó.

~~~nginx
upstream rr_demo {
    server 127.0.0.1:19081 weight=3;
    server 127.0.0.1:19082 weight=1;
    server 127.0.0.1:19083 weight=1;
}

# Backend A.
server {
    listen 127.0.0.1:19081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=A; port=$server_port; uri=$request_uri\n";
    }
}

# Backend B.
server {
    listen 127.0.0.1:19082;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=B; port=$server_port; uri=$request_uri\n";
    }
}

# Backend C.
server {
    listen 127.0.0.1:19083;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "backend=C; port=$server_port; uri=$request_uri\n";
    }
}

# Proxy gửi từng request tới rr_demo.
server {
    listen 127.0.0.1:18088;
    server_name _;

    location / {
        proxy_pass http://rr_demo;
        proxy_set_header Host $host;

        # Chỉ dùng trong lab để nhìn thấy peer.
        add_header X-Lab-Upstream $upstream_addr always;
    }
}
~~~

Không dùng chung cổng lab với dịch vụ đang chạy. Đây là môi trường **chỉ lắng nghe localhost**, không công khai nhãn backend qua một endpoint production. Trong môi trường thật, muốn biết đích được chọn nên ưu tiên **access log nội bộ** thay vì phản hồi địa chỉ IP upstream cho client.

### 6.1. Kiểm tra cấu hình và thử từng backend

Sau khi cấu hình được đưa vào file Nginx đã include:

~~~bash
sudo nginx -t
sudo nginx -s reload

# Kiểm tra từng backend giả lập.
curl -sS http://127.0.0.1:19081/identify
curl -sS http://127.0.0.1:19082/identify
curl -sS http://127.0.0.1:19083/identify

# Kiểm tra proxy công khai trong phạm vi lab.
curl -i http://127.0.0.1:18088/identify
~~~

Ba lệnh trực tiếp tới backend lần lượt phải cho ra **backend=A**, **backend=B**, **backend=C**. Request tới cổng **18088** được Nginx chọn qua rr_demo, và header **X-Lab-Upstream** chỉ địa chỉ upstream trong phản hồi lab.

Nếu Nginx được quản lý bởi systemd, có thể dùng **systemctl reload nginx** thay cho lệnh gửi tín hiệu trực tiếp; không cần làm cả hai liên tục. Nếu **nginx -t** báo lỗi hoặc cổng bị sử dụng, sửa cấu hình trước khi thử phân phối request.

### 6.2. Gửi nhiều request và đếm lựa chọn

Trên shell có hỗ trợ vòng lặp của Bash:

~~~bash
# In 20 response từ proxy.
for i in $(seq 1 20); do
    curl -sS http://127.0.0.1:18088/identify
done
~~~

Tổng trọng số là **5**, tỷ lệ kỳ vọng **A 60%**, **B 20%**, **C 20%**. Khi backend đều khỏe, cấu hình không đổi và không có retry, trong 20 request có thể quan sát các con số gần:

~~~text
backend=A -> khoảng 12 lần
backend=B -> khoảng 4 lần
backend=C -> khoảng 4 lần
~~~

Không khẳng định **mọi** lượt chạy đúng tuyệt đối 12/4/4. Mục đích là hiểu tỷ lệ **3:1:1**. Nên chạy số request lớn hơn và quan sát nhiều lượt nếu muốn so sánh phân phối; các cấu hình nhiều worker và trạng thái retry có thể ảnh hưởng cửa sổ đo ngắn.

Có thể chỉ lấy nhãn backend và tổng hợp:

~~~bash
for i in $(seq 1 100); do
    curl -sS http://127.0.0.1:18088/identify \
      | cut -d ';' -f 1
done | sort | uniq -c
~~~

Kết quả kỳ vọng về mặt tỷ lệ là xấp xỉ **60 / 20 / 20**. Đó là **số lần chọn được quan sát từ phản hồi**, chưa phản ánh trường hợp request lỗi không nhận được body.

### 6.3. Thay weight, kiểm tra sự khác biệt

Thử trên lab, đổi:

~~~nginx
upstream rr_demo {
    server 127.0.0.1:19081 weight=1;
    server 127.0.0.1:19082 weight=2;
    server 127.0.0.1:19083 weight=1;
}
~~~

Sau **nginx -t** và reload, chạy lại 100 request. Tỷ lệ mục tiêu bây giờ là **25% A**, **50% B**, **25% C**. Sự khác biệt do trọng số thay đổi, không cần sửa bất kỳ location hoặc proxy_pass nào.

### 6.4. Trường hợp lab không chứng minh được

Ba server giả lập **nằm trong cùng tiến trình Nginx**, nên lab trên **chỉ chứng minh cơ chế phân phối request**. Nó không mô phỏng được đầy đủ nhiều máy backend có CPU/ổ đĩa/mạng riêng, mức chịu tải khác nhau, backend bị treo nhưng vẫn mở TCP port, hoặc failover an toàn với request POST đang được xử lý.

Không dùng tỷ lệ đếm từ lab để kết luận weight tối ưu cho production. Để chọn weight thực tế, cần đo ứng dụng khi chạy trên các instance độc lập và với dữ liệu/độ phức tạp request đại diện.

## 7. Khi một backend lỗi: weight và khả năng chọn lại

Weight chỉ áp dụng giữa các backend **đang đủ điều kiện để Nginx lựa chọn**. Nếu A với weight=3 bị đánh dấu tạm thời không khả dụng, các backend còn lại B và C có thể nhận thêm request, với tỷ lệ tương ứng **1:1** trong ví dụ.

Nginx có các tham số thường dùng:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 weight=1 max_fails=2 fail_timeout=10s;
    server 10.0.1.13:8080 weight=1 max_fails=2 fail_timeout=10s;
}
~~~

- **max_fails=2**: số lần thử giao tiếp thất bại được tính theo các quy tắc thất bại của upstream trong khoảng **fail_timeout**, trước khi backend được coi tạm thời không khả dụng.
- **fail_timeout=10s**: vừa là khoảng thời gian để đếm những thất bại theo tham số này, vừa là thời gian server có thể bị tạm coi không khả dụng trước khi được thử lại.
- Những thất bại nào được tính còn phụ thuộc **proxy_next_upstream** và điều kiện lỗi. Một backend trả HTTP 500 không nhất thiết bị đánh dấu hỏng như một lỗi kết nối; cần xác định loại lỗi trong cấu hình.

Với Nginx Open Source thông thường, đây là **cơ chế kiểm tra thất bại thụ động dựa trên request**, không phải việc Nginx tự chủ động liên tục gửi request health-check hoàn chỉnh tới từng backend. Tính năng active health check chuyên biệt phụ thuộc phiên bản/sản phẩm/module. Không suy rằng **weight cao** đồng nghĩa health check được chạy nhiều hơn.

### 7.1. down, backup và thay đổi nhóm

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 down;
    server 10.0.1.14:8080 backup;
}
~~~

Trong cấu hình minh họa này:

- **down** loại 10.0.1.13 khỏi lựa chọn bình thường, thường hữu ích khi bảo trì và cấu hình được reload.
- **backup** là server dự phòng, thường chỉ được chọn khi các server chính không khả dụng theo logic upstream. Nó không có nghĩa backend dự phòng nhận một tỷ lệ weight nhỏ trong mọi request bình thường.

Ví dụ dùng thuật toán round robin cơ bản; không ghép tùy tiện backup vào mọi thuật toán khác mà chưa kiểm tra ràng buộc hỗ trợ của phiên bản Nginx.

### 7.2. Retry không có nghĩa mọi request sẽ an toàn khi gửi lại

Cấu hình:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_next_upstream error timeout;
}
~~~

Cho phép Nginx cân nhắc chuyển sang upstream khác trong những loại lỗi đã liệt kê và còn điều kiện để thử lại. Tuy nhiên:

- Nếu Nginx đã gửi response tới client, nó không thể tùy ý thay response bằng kết quả từ backend khác.
- Nếu request không idempotent như POST tạo đơn hàng, việc phát lại có thể gây thao tác trùng; Nginx mặc định có các giới hạn cho retry những request đã gửi đến upstream. **Không bật non_idempotent bừa bãi** chỉ để tăng tỷ lệ thành công.
- Khi đã bắt đầu stream request body lên upstream với **proxy_request_buffering off**, khả năng chuyển request sang backend khác bị hạn chế đáng kể.
- Backend vẫn phải thiết kế idempotency key, transaction và chống xử lý trùng cho các API có tác dụng phụ.

Khi phân tích log, một request client có thể tạo **nhiều lần thử upstream**; vì vậy tổng số lượt gọi thực tế tới backend không nhất thiết bằng số request từ client.

## 8. Round robin so với các thuật toán lựa chọn khác

Các thuật toán khác giải quyết những mục tiêu khác nhau:

| Phương pháp | Ý tưởng chính | Khi nên cân nhắc | Hạn chế cần biết |
| --- | --- | --- | --- |
| **Round robin** | Chọn lần lượt backend đủ điều kiện | Backend tương đối đồng đều, request tương đối giống nhau | Không đo độ nặng của mỗi request |
| **Weighted round robin** | Phân bổ tần suất chọn theo weight | Backend có năng lực khác nhau hoặc muốn kiểm soát tỷ lệ danh nghĩa | Weight tĩnh không tự điều chỉnh theo tải hiện thời |
| **least_conn** | Ưu tiên backend có ít kết nối đang hoạt động tương đối với weight | Request dài/không đồng đều về thời gian | Số kết nối không hoàn toàn phản ánh CPU hay latency |
| **ip_hash** | Dùng IP client để có xu hướng chọn cùng backend | Một số nhu cầu affinity dựa IP | NAT/CDN khiến nhiều user chung IP; không thay thế session store |
| **hash ... consistent** | Băm khóa để định tuyến nhất quán hơn khi nhóm thay đổi | Muốn cùng một khóa đi tới backend theo quy ước | Không phải cân bằng tải động theo độ trễ |

Ví dụ cấu hình **least_conn** là một phương án khác thay thế round robin:

~~~nginx
upstream api_pool {
    least_conn;
    server 10.0.1.11:8080 weight=3;
    server 10.0.1.12:8080 weight=1;
    server 10.0.1.13:8080 weight=1;
}
~~~

Ở đây, **weight** vẫn có vai trò trong cách least_conn so sánh số kết nối có tính đến trọng số; nhưng không nên suy tỷ lệ request sẽ luôn chính xác 3:1:1 như mô hình weighted round robin lý tưởng. Các cấu hình upstream cùng tên trong bài là **các phương án thay thế**, không đặt trùng trong một ngữ cảnh http đang chạy.

### 8.1. Vì sao session không tự trở nên “sticky” với round robin?

Client có thể gửi lần đầu đến A, lần sau đến B. Nếu A lưu session chỉ trong RAM của chính nó, B có thể không tìm thấy session, gây lỗi đăng nhập hoặc giỏ hàng. Weight không giải quyết vấn đề này.

Giải pháp kiến trúc phổ biến là sử dụng **session store dùng chung**, token có thể được xác minh bởi mọi instance, hoặc cơ chế affinity được thiết kế có ý thức. Không nên mặc định rằng dùng cùng một hostname sẽ khiến một client luôn đi một backend.

### 8.2. Backend không đồng bộ phiên bản cũng gây lỗi

Weighted round robin có thể làm lỗi xuất hiện “lúc được lúc không” nếu chỉ một backend đang chạy phiên bản cũ, thiếu route hoặc cấu hình database khác. Khi thay weight, tần suất gặp lỗi có thể đổi, nhưng nguyên nhân thật vẫn là **khác biệt trạng thái backend**, không phải bản thân thuật toán sai.

## 9. Các yếu tố làm phân phối quan sát khác tỷ lệ weight

### 9.1. Mỗi request có chi phí khác nhau

Nếu request tới A chủ yếu là upload lớn còn request tới B chủ yếu là GET cache miss nhẹ, dù A nhận ít request hơn vẫn có thể quá tải. Weight không phân loại độ phức tạp nghiệp vụ của từng request.

### 9.2. Request đồng thời và nhiều worker

Các worker Nginx xử lý request độc lập theo cơ chế runtime, một số trạng thái lựa chọn upstream có thể không được chia sẻ nếu cấu hình không dùng vùng trạng thái tương ứng. Lượt chọn trong một cửa sổ ngắn từ nhiều worker vì vậy không giống một con trỏ round robin duy nhất của một script mô phỏng.

### 9.3. Cache làm giảm số request đi upstream

Nếu **proxy_cache** phục vụ một phần lớn GET từ cache, các lượt này có thể **không đi tới backend**, nên không tham gia phân phối upstream cho những cache hit. Để đánh giá weight, phải phân biệt **request vào Nginx** với **request thực sự được proxy lên upstream**.

### 9.4. Kết nối dài và streaming

Một WebSocket được nâng cấp thành kết nối dài hoặc một request gRPC streaming có thể giữ backend bận lâu. Round robin thông thường không cân bằng lại một stream đang hoạt động chỉ vì backend khác rảnh hơn. Đối với WebSocket qua proxy cần header Upgrade/Connection và timeout phù hợp; đối với gRPC sử dụng **grpc_pass** và cấu hình HTTP/2 liên quan, không coi cấu hình HTTP proxy_pass là thay thế trực tiếp.

### 9.5. Backend lỗi, retry hoặc bị loại khỏi nhóm

Khi một peer bị đánh dấu không khả dụng, các peer còn lại phải nhận phần nhiều traffic hơn. Nếu request được retry, một request từ client có thể xuất hiện trong log của hai backend. Số response 200 cuối cùng không phản ánh đầy đủ số lần backend từng được thử.

### 9.6. Thay đổi DNS, số instance hoặc weight

Khi thêm/bớt instance, reload cấu hình hoặc thay weight, trạng thái phân phối có thể thay đổi. Các request lâu dài đã được chuyển tới backend cũ không nhất thiết được di chuyển sang server mới. Cần xét quá trình draining, kết nối còn sống, khả năng dừng nhận traffic và tác động tới session.

## 10. Logging và đo kiểm tỷ lệ thực tế

Để đánh giá weight, cần biết **Nginx đã chọn upstream nào**, request nào lỗi và thời gian xử lý. Ví dụ trong ngữ cảnh **http**:

~~~nginx
log_format lb_trace
    'request_id="$request_id" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/lb-trace.log lb_trace;
~~~

Các biến quan trọng:

| Biến | Giá trị quan sát | Cách sử dụng |
| --- | --- | --- |
| **$upstream_addr** | Địa chỉ backend mà Nginx liên hệ, có thể gồm nhiều giá trị nếu retry | Phân phối thực tế tới từng upstream |
| **$upstream_status** | Mã phản hồi tương ứng những lần upstream được thử | Nhận biết lỗi/response từ backend |
| **$upstream_response_time** | Thời gian phản hồi liên quan đến upstream, có thể nhiều giá trị | So sánh latency theo backend |
| **$request_time** | Thời gian xử lý phía Nginx cho toàn request | Phân biệt thời gian client/upstream |
| **$status** | Mã cuối Nginx trả client | Không chỉ ra mọi upstream đã được thử |
| **$request_id** | ID dùng liên kết các log | Correlate với backend trace/log |

**Lưu ý:** khi retry, các trường upstream có thể gồm **nhiều giá trị** thay vì chỉ một. Một dòng access log do client tạo có thể tương ứng hơn một lần thử backend. Nếu muốn tính chính xác traffic và tỷ lệ thành công của từng instance, cần định nghĩa rõ mẫu số: **request client**, **attempt tới backend**, hay **response cuối**.

### 10.1. Đếm request là bước đầu, không phải toàn bộ bức tranh

Các số liệu hữu ích cho từng backend:

- Số request và tỷ lệ HTTP 2xx/4xx/5xx.
- p50/p95/p99 thời gian phản hồi.
- Kết nối đang hoạt động và độ sâu hàng đợi xử lý.
- CPU, memory, I/O, số request đang chờ database hoặc cache.
- Số lần bị retry, timeout, connection refused và backend tạm bị loại.
- Tỷ lệ traffic theo endpoint/HTTP method, đặc biệt upload hoặc tác vụ nặng.

Một backend weight=3 nhưng có CPU sử dụng 95% và p99 cao hơn backend weight=1 là dấu hiệu cần điều tra hoặc điều chỉnh kiến trúc; đừng kết luận rằng Nginx sai chỉ vì tỷ lệ chọn request đúng.

### 10.2. Vì sao không nên chỉ nhìn trạng thái 200?

Ví dụ Nginx thử A, gặp kết nối lỗi rồi retry tới B và trả **200**. Client nhìn thấy 200, nhưng A đã có một lượt thất bại. Nếu chỉ đếm response 200 theo backend cuối, bạn có thể đánh giá sai tỷ lệ lỗi hoặc sức khỏe A.

Ở production, kết hợp Nginx access/error log, log backend, metrics upstream và phân tích retry để tách **phân phối lượt chọn**, **số response thành công** và **tải ứng dụng**.

## 11. Quy trình chọn weight cho một hệ thống thật

1. **Xác nhận các backend tương đương về chức năng:** cùng API contract, dữ liệu, quyền truy cập và phiên bản tương thích.
2. **Đo công suất cơ sở:** thử tải cùng một bộ request đại diện trên từng loại máy/instance và ghi latency/CPU.
3. **Đặt weight tương đối:** ví dụ một backend chịu được khoảng gấp đôi request hữu ích ở SLA mục tiêu thì cân nhắc tỷ lệ **2:1**, không mặc định đúng trong mọi workload.
4. **Giữ giới hạn request và timeout hợp lý:** load balancing không tự thay thế client_max_body_size, rate limit hoặc kiểm tra sức khỏe.
5. **Cấu hình upstream và location:** đặt upstream ở http, proxy_pass tới tên upstream, kiểm tra URI và header backend cần.
6. **nginx -t, reload:** áp dụng thay đổi có kiểm soát; tránh làm gián đoạn lưu lượng không cần thiết.
7. **Kiểm thử request bình thường, concurrency và lỗi:** đo phân phối, response, tải backend; thử một server mất kết nối trong môi trường lab.
8. **Theo dõi sau khi đổi:** nhìn số request, latency, 5xx, retry, connection và queue, không chỉ con số tỷ lệ weight.
9. **Chuẩn bị rollback:** lưu cấu hình trước, xác định ngưỡng bất thường và khả năng khôi phục weight.

Thay weight là một **thay đổi vận hành**, không phải nâng cấp khả năng xử lý của ứng dụng. Nếu tổng request vượt công suất cộng lại của tất cả backend, tăng weight của một server chỉ chuyển áp lực, không tạo thêm công suất.

### 11.1. Ví dụ quyết định cho hai loại instance

Giả sử hai instance cùng API:

~~~text
A: xử lý ổn định khoảng 600 request/s ở mục tiêu latency
B: xử lý ổn định khoảng 300 request/s ở cùng workload
~~~

Tỷ lệ khởi đầu có thể là **A:B = 2:1**:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 weight=2;
    server 10.0.1.12:8080 weight=1;
}
~~~

Khi lưu lượng khoảng 600 request/s và các request tương đối giống nhau, kỳ vọng lựa chọn xấp xỉ **400 request/s tới A** và **200 tới B**. Nhưng trong thực tế cần kiểm tra request nặng/nhẹ, session, network, cache hit, lỗi và cách đo thông lượng trước khi coi trọng số này là tối ưu.

## 12. Bảo mật và kiến trúc đi kèm cân bằng tải

Trong mô hình Nginx reverse proxy nhiều backend:

- **Không để backend nội bộ bị truy cập công khai ngoài kiểm soát.** Nếu client có thể gọi trực tiếp một backend, nó có thể bỏ qua TLS edge, rate limit, logging hoặc chính sách auth đặt ở Nginx.
- **Không dùng weight để thay phân quyền.** Mọi backend trong pool phải thực thi xác thực, phân quyền và kiểm tra dữ liệu như nhau.
- **Host, X-Forwarded-For và X-Forwarded-Proto** là thông tin cần xử lý theo ranh giới tin cậy. Một client gửi XFF giả không được phép tự tạo quyền hoặc thay IP trong rate limit.
- **Session và dữ liệu phải nhất quán:** lưu state bền vững hoặc chia sẻ phù hợp giữa các instance, thay vì vô tình phụ thuộc vào request đi cùng một máy.
- **TLS từ Nginx tới backend** là lựa chọn riêng với TLS từ client tới Nginx. Dùng proxy_pass http:// không tự mã hóa kết nối nội bộ.
- **Cache, limit_req, logging và chính sách WebSocket** có thể khác nhau theo location; cần chắc chắn request đi đúng nhánh trước khi đánh giá cân bằng tải.
- **Request có tác dụng phụ** như đặt hàng/thanh toán cần idempotency và transaction an toàn khi có retry, failover hoặc client gửi lại.

## 13. Các lỗi thường gặp khi triển khai round robin và weight

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| Mỗi request dường như luôn vào cùng backend | Lab đo quá ít; cache; sticky ở tầng khác; cấu hình upstream khác thực tế | Xem nginx -T, upstream_addr, bypass cache trên môi trường test |
| A nhận nhiều traffic hơn dự kiến | Weight tính sai tỷ lệ, peer khác lỗi, retry hoặc nhiều worker | Kiểm tra tổng weight, trạng thái peers, log retry |
| Sau đổi weight có nhiều 502 | Một backend chưa sẵn sàng hoặc sai IP/port | nginx -t, error log, kết nối TCP và backend |
| Một số request 404 luân phiên | Các backend không cùng API version/route hoặc dữ liệu | Gọi từng backend trực tiếp trong mạng tin cậy, đối chiếu deploy |
| Đăng nhập lúc được lúc mất | Session lưu riêng từng instance | Chia sẻ session hoặc thiết kế token/affinity phù hợp |
| Round robin “đều” nhưng p99 cao | Request không đồng đều, instance chậm hoặc quá tải | Metrics per backend và endpoint, cân nhắc thuật toán khác |
| Gửi POST bị xử lý trùng | Retry/client resend, thiếu idempotency | Trace request ID, transaction, cấu hình proxy_next_upstream |
| WebSocket kết nối lâu dồn vào một server | Phân phối khi mở kết nối không cân bằng lại stream đang chạy | Đếm active connection và thời gian giữ |
| Cache hit nhiều làm tỉ lệ upstream khác | Nginx không proxy cache hit | Tách request client và request lên upstream |
| Client gửi request tới backend ngoài pool | Một location khác proxy_pass tới tên upstream khác | Xem server_name, location và proxy_pass thực sự khớp |

Nếu gặp **502/504**, ưu tiên xác định kết nối Nginx → upstream có hoạt động và backend có phản hồi đúng thời gian không, thay vì chỉ tăng weight. Nếu gặp **404** xảy ra ngẫu nhiên, hãy xác định backend có cùng route và Nginx có gửi đúng URI sau proxy_pass hay không.

## 14. Bài tập suy luận và thực hành

### Tình huống A — Ba backend có cùng công suất

Bạn có ba backend cùng cấu hình, mỗi request có chi phí tương tự. Hãy viết một upstream theo round robin mặc định và location /api/ chuyển request đến đó. Sau 600 request ổn định, dự đoán khoảng bao nhiêu lượt được chọn cho mỗi backend nếu không lỗi hay retry.

**Gợi ý:** bỏ các thuật toán chọn đặc biệt; weight ngầm định bằng 1, tỷ lệ xấp xỉ **200:200:200**.

### Tình huống B — Máy A mạnh gấp ba

Máy A chịu được khoảng ba lần lượng công việc so với B/C dưới cùng workload. Hãy cấu hình **A:B:C=3:1:1**, tính tỷ lệ và dự đoán số request từ nhóm 500 request được chọn cho từng backend.

**Gợi ý:** tổng weight bằng 5, kỳ vọng **A khoảng 300**, **B khoảng 100**, **C khoảng 100**.

### Tình huống C — Thay weight đồng loạt

Một đồng nghiệp đổi **3:1:1** thành **6:2:2** để “tăng gấp đôi sức xử lý”. Hãy giải thích tỷ lệ phân phối có đổi không, và vì sao chỉ thay các số weight không thể tạo thêm CPU hoặc throughput.

### Tình huống D — Một peer tạm bị loại

Nhóm có A:B:C=3:1:1, sau một chuỗi lỗi A bị đánh dấu tạm không khả dụng. Hãy tính lại tỷ lệ kỳ vọng giữa B và C và giải thích vì sao tỷ lệ 60:20:20 ban đầu không áp dụng trong thời gian A bị loại.

### Tình huống E — Backend phiên bản cũ

Client thấy một số request **/api/v2/orders** trả 404 nhưng phần lớn trả 200. Nginx load balancing qua ba backend với weight bằng nhau. Chỉ backend C chưa có route /api/v2/orders.

**Yêu cầu:** mô tả cách dùng **$upstream_addr**, **$upstream_status** và log backend để xác định nguyên nhân; vì sao tăng weight của A không phải cách sửa chuẩn?

### Tình huống F — Upload và POST tạo đơn hàng

Hệ thống có **proxy_request_buffering off**, backend A đang nhận POST với body lớn thì kết nối thất bại. Có nên bật retry sang B cho mọi POST ngay lập tức không? Hãy giải thích giới hạn phát lại body, idempotency và trường hợp backend có thể đã xử lý một phần request.

### Tình huống G — WebSocket và cache

Một hệ thống nhận 50.000 request GET thông thường, 10.000 cache hit và 100 WebSocket sống rất lâu. Có đủ dữ liệu để kết luận backend được cân bằng tốt chỉ bằng tỷ lệ weight và số HTTP 200 không? Bạn cần thêm metric nào về request được proxy, thời gian kết nối và tài nguyên backend?

### Câu hỏi tự kiểm tra

1. Nếu upstream không khai báo thuật toán, Nginx thường dùng phương pháp nào?
2. **weight** mặc định của một server trong upstream là bao nhiêu?
3. Khi weight là **5:3:2**, tỷ lệ request kỳ vọng là bao nhiêu?
4. Thay **2:1** thành **4:2** có thay đổi tỷ lệ danh nghĩa không?
5. Weight có giới hạn số kết nối đồng thời hoặc tự đo CPU không?
6. Vì sao số lượt được chọn có thể khác tỷ lệ kỳ vọng trong một khoảng đo ngắn?
7. **proxy_pass http://api_pool** và **proxy_pass http://api_pool/** khác nhau ở điều gì ngoài việc cùng dùng một upstream?
8. Cache hit có tham gia bộ chọn upstream theo cách một request được proxy bình thường không?
9. Khi backend đang được coi là không khả dụng, các trọng số còn lại có ý nghĩa gì?
10. **max_fails** và **fail_timeout** giúp điều khiển điều gì? Chúng có đồng nghĩa active health check không?
11. Tại sao retry một POST tạo đơn hàng có thể gây xử lý trùng?
12. Session chỉ lưu trong RAM backend gặp vấn đề gì với round robin?
13. Vì sao số request không phản ánh đầy đủ tải của WebSocket hoặc gRPC streaming?
14. Biến Nginx nào giúp xem upstream đã được gọi, trạng thái và thời gian của nó?
15. Vì sao phải kiểm tra cả auth, TLS, allowlist, rate limit và log khi thay đổi cân bằng tải?

**Kết luận:** round robin phân phối request giữa các server upstream; **weight** cho phép điều chỉnh tỷ lệ lựa chọn khi năng lực hoặc mục tiêu phân phối của các backend khác nhau. Với Nginx, hãy cấu hình **upstream** và **server ... weight=N** trong ngữ cảnh http, cho **location** proxy tới tên upstream, rồi kiểm thử tỷ lệ bằng nhiều request và log **$upstream_addr**. Không coi weight là bảo đảm về CPU, latency, failover hoặc session: vận hành hiệu quả cần xét trạng thái backend, retry, caching, kết nối dài, khả năng xử lý thực tế và các chính sách bảo mật ở mọi tầng.
