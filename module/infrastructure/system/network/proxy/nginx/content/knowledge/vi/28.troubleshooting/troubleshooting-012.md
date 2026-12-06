# Vòng lặp chuyển hướng và ứng dụng nhận sai giao thức hoặc tên miền

Một ứng dụng phía sau Nginx có thể liên tục chuyển hướng giữa HTTP và HTTPS, giữa tên miền www và tên miền chính, hoặc tạo URL tuyệt đối trỏ tới hostname nội bộ. Người dùng thấy lỗi “too many redirects”, trang đăng nhập lặp lại hoặc liên kết trả về sai domain. Những lỗi này thường xuất hiện khi nhiều lớp cùng thực hiện redirect hoặc ứng dụng không biết request gốc của client dùng giao thức và hostname nào.

Trong kiến trúc reverse proxy, ứng dụng thường chỉ nhìn thấy kết nối từ Nginx. Nếu client truy cập HTTPS nhưng Nginx chuyển tiếp tới ứng dụng bằng HTTP, ứng dụng có thể hiểu nhầm request gốc là HTTP rồi tiếp tục redirect sang HTTPS. Nếu TLS được kết thúc ở load balancer phía trước Nginx, biến **$scheme** của Nginx có thể vẫn là **http** dù client đã dùng HTTPS. Tương tự, nếu Nginx chuyển **Host** nội bộ hoặc không chuyển tiếp hostname công khai, ứng dụng có thể sinh redirect tới domain sai.

Muốn xử lý dứt điểm, cần vẽ lại đường đi của request, xác định nơi kết thúc TLS, chuẩn hóa Host và các forwarded headers, cấu hình ứng dụng tin đúng proxy, rồi kiểm tra từng response Location trong chuỗi redirect. Bài học này hướng dẫn cách chẩn đoán và sửa các lỗi đó ở Nginx và ứng dụng phía sau.

## 1. Vì sao proxy gây vòng lặp chuyển hướng?

Một redirect là response 3xx có header **Location** yêu cầu client gửi request tới URL khác. Redirect loop xảy ra khi các thành phần liên tục chuyển request qua lại mà không đi tới trang đích ổn định.

Ví dụ:

~~~text
Browser --HTTPS--> Load Balancer --HTTP--> Nginx --HTTP--> Application
   ^                                                  |
   |                                                  |
   +---------------- 302 Location: https://... ------+
~~~

Client đã dùng HTTPS ở ngoài, nhưng ứng dụng chỉ nhìn thấy HTTP từ proxy. Ứng dụng cho rằng request chưa an toàn và trả redirect sang HTTPS. Client gửi lại HTTPS tới load balancer; load balancer lại chuyển HTTP vào trong; ứng dụng tiếp tục redirect. Chu trình lặp lại.

Các nguyên nhân phổ biến:

- TLS được kết thúc ở load balancer nhưng Nginx hoặc ứng dụng chỉ nhìn thấy HTTP.
- Nginx kết thúc TLS nhưng không gửi **X-Forwarded-Proto** cho ứng dụng.
- Ứng dụng không được cấu hình để tin forwarded headers từ proxy hợp lệ.
- Nginx và ứng dụng cùng thực hiện redirect HTTP sang HTTPS mà không thống nhất giao thức bên ngoài.
- Nhiều lớp cùng canonicalize hostname, ví dụ www sang apex và apex lại quay về www.
- Host header hoặc forwarded host không được chuyển tiếp đúng.
- Ứng dụng tạo absolute URL từ hostname nội bộ hoặc port nội bộ.
- Cookie xác thực không được gửi lại do domain, path, Secure hoặc SameSite không phù hợp; ứng dụng tưởng người dùng chưa đăng nhập và redirect về login liên tục.
- Redirect của ứng dụng bị Nginx viết lại không đúng bằng **proxy_redirect**.
- Browser lưu redirect 301/308 hoặc HSTS khiến kết quả thử nghiệm khác với request mới.

## 2. Xác định kiến trúc TLS và đường đi của request

Trước khi chỉnh cấu hình, hãy xác định thành phần nào nhận kết nối HTTPS và nơi TLS được giải mã.

### 2.1. Nginx trực tiếp kết thúc TLS

~~~text
Client --HTTPS--> Nginx --HTTP--> Application
~~~

Nginx nhận kết nối HTTPS. Trong server block TLS, **$scheme** là **https**. Khi proxy tới ứng dụng bằng HTTP, Nginx phải truyền thông tin giao thức công khai:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Port $server_port;
}
~~~

Ứng dụng cần được cấu hình để tin các forwarded headers do Nginx gửi từ nguồn đáng tin cậy. Khi nhận **X-Forwarded-Proto: https**, ứng dụng có thể tạo URL HTTPS, đánh dấu cookie Secure và không redirect sang HTTPS thêm lần nữa.

Nếu Nginx cũng phục vụ HTTP trên port 80, có thể chuyển HTTP sang HTTPS tại Nginx bằng hostname canonical cố định:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}
~~~

Dùng hostname đã được xác định cho virtual host. Không phản chiếu một Host bất kỳ vào Location nếu chưa có allowlist và kiểm soát Host header; điều đó có thể tạo open redirect hoặc URL độc hại.

### 2.2. Load balancer kết thúc TLS trước Nginx

~~~text
Client --HTTPS--> Load Balancer --HTTP--> Nginx --HTTP--> Application
~~~

Đây là tình huống dễ gây redirect loop. Kết nối từ load balancer tới Nginx là HTTP, vì vậy **$scheme** ở Nginx là **http**. Nhưng giao thức bên ngoài mà client sử dụng là HTTPS.

Load balancer nên:

1. Xóa hoặc ghi đè forwarded headers do client gửi vào.
2. Tạo một giá trị **X-Forwarded-Proto** đáng tin cậy, thường là **https** hoặc **http** theo kết nối ngoài.
3. Gửi hostname công khai qua Host hoặc **X-Forwarded-Host** theo thiết kế.
4. Chỉ cho phép các nguồn load balancer hợp lệ kết nối tới listener nội bộ của Nginx.

Nginx có thể chuyển tiếp giao thức ngoài đã được load balancer xác thực:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
    proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
}
~~~

Cấu hình này chỉ an toàn khi Nginx chỉ nhận traffic từ load balancer đáng tin cậy và load balancer luôn ghi đè các header đầu vào bằng giá trị do chính nó xác định. Nếu client có thể kết nối trực tiếp tới Nginx và tự đặt **X-Forwarded-Proto: https**, client có thể giả mạo giao thức bên ngoài.

Ví dụ này giả định load balancer giữ hostname công khai trong Host. Nếu load balancer thay Host bằng hostname nội bộ nhưng đặt hostname công khai trong X-Forwarded-Host, Nginx phải chuyển tiếp giá trị X-Forwarded-Host đã được xác thực thay vì dùng **$host**. Chỉ làm vậy khi load balancer xóa giá trị do client gửi và hostname được giới hạn theo danh sách domain hợp lệ.

Nếu chỉ phục vụ một hostname HTTPS cố định và load balancer luôn kết thúc TLS, có thể đặt giá trị công khai theo cấu hình rõ ràng, ví dụ **X-Forwarded-Proto https** và **X-Forwarded-Port 443**. Không dùng cách cố định này nếu cùng listener nhận cả HTTP và HTTPS bên ngoài.

### 2.3. Load balancer kết thúc TLS và kết nối HTTPS tới Nginx

~~~text
Client --HTTPS--> Load Balancer --HTTPS--> Nginx --HTTP--> Application
~~~

Trong trường hợp này, Nginx cũng nhận HTTPS nên **$scheme** thường là **https**. Tuy nhiên, cần xác minh load balancer có giữ hostname, SNI và forwarded headers đúng như thiết kế hay không. Nếu load balancer dùng HTTPS tới Nginx với hostname nội bộ, **$host** hoặc **$server_name** có thể không phải hostname công khai.

Dù TLS được mã hóa trên cả hai chặng, ứng dụng vẫn cần biết URL công khai mà client sử dụng. Forwarded host và port cần phản ánh endpoint công khai, không phải địa chỉ nội bộ của Nginx.

### 2.4. Vẽ sơ đồ trước khi sửa

Ghi rõ cho từng chặng:

| Chặng | Giao thức | Hostname/port nhìn thấy | Thành phần tạo forwarded headers |
|---|---|---|---|
| Client → Edge | HTTP hoặc HTTPS | Domain công khai | Client có thể gửi header không đáng tin |
| Edge → Nginx | HTTP hoặc HTTPS | Host/SNI theo cấu hình edge | Load balancer phải chuẩn hóa |
| Nginx → App | HTTP hoặc HTTPS | Host được Nginx gửi | Nginx chuyển tiếp giá trị đã xác thực |
| App → Client | Response 3xx hoặc nội dung | Location do app hoặc Nginx tạo | Cần kiểm tra nguồn redirect |

Không suy ra giao thức bên ngoài từ giao thức giữa Nginx và upstream. Hai chặng có thể dùng giao thức khác nhau.

## 3. Phân biệt các biến Host và scheme trong Nginx

Các biến này có ý nghĩa khác nhau. Dùng nhầm biến là nguyên nhân phổ biến khiến ứng dụng nhận sai domain hoặc port.

| Biến | Ý nghĩa |
|---|---|
| **$scheme** | Giao thức của kết nối hiện tại tới Nginx: http hoặc https |
| **$host** | Host đã được Nginx xác định từ request line/Host header hoặc server name phù hợp; thường không chứa port |
| **$http_host** | Giá trị Host header nhận được từ client, thường giữ cả port nếu client gửi |
| **$server_name** | Tên server block được chọn theo cấu hình Nginx |
| **$server_port** | Port local mà request kết nối tới Nginx |
| **$request_uri** | URI gốc gồm query string |
| **$uri** | URI hiện tại đã chuẩn hóa, không gồm query string |
| **$http_x_forwarded_proto** | Giá trị X-Forwarded-Proto nhận từ hop trước |
| **$http_x_forwarded_host** | Giá trị X-Forwarded-Host nhận từ hop trước |
| **$http_x_forwarded_port** | Giá trị X-Forwarded-Port nhận từ hop trước |

### 3.1. Chuyển tiếp Host đúng cách

Mặc định, Nginx proxy tới upstream có thể gửi Host theo tên upstream trong **proxy_pass**. Nếu ứng dụng cần hostname công khai, khai báo rõ:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Host $host;
~~~

**$host** thường phù hợp khi Nginx đã chọn đúng virtual host và hostname được giới hạn bởi server_name. **$http_host** giữ nguyên Host header đầu vào, có thể bao gồm port; chỉ dùng khi ứng dụng thực sự cần giá trị đó và Host đã được kiểm soát.

Nếu ứng dụng chỉ phục vụ một domain canonical, có thể đặt Host cố định:

~~~nginx
proxy_set_header Host app.example.com;
proxy_set_header X-Forwarded-Host app.example.com;
~~~

Cách này tránh phụ thuộc vào Host tùy ý của client. Với nhiều domain hợp lệ, dùng virtual host riêng hoặc mapping allowlist rõ ràng.

### 3.2. Chuyển tiếp giao thức đúng cách

Khi Nginx trực tiếp nhận HTTPS:

~~~nginx
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Khi Nginx nhận HTTP từ load balancer đã kết thúc TLS, **$scheme** không đại diện cho giao thức client. Khi đó, chuyển tiếp forwarded proto đã được load balancer xác thực, hoặc dùng một giá trị cố định nếu listener chỉ nhận một loại giao thức ngoài.

Không lấy **$http_x_forwarded_proto** từ mọi client trên Internet rồi tin ngay. Forwarded headers là dữ liệu đầu vào có thể bị giả mạo trừ khi được ghi đè và bảo vệ tại trust boundary.

### 3.3. Chú ý quy tắc kế thừa của proxy_set_header

Các directive **proxy_set_header** được kế thừa từ cấp trên chỉ khi cấp hiện tại không khai báo directive proxy_set_header nào. Ví dụ, nếu cấu hình chung ở context http có Host, X-Forwarded-Proto và X-Forwarded-For, nhưng một location khai báo thêm một proxy_set_header riêng, các header cấp trên có thể không còn được kế thừa như mong đợi.

Để tránh ứng dụng nhận thiếu Host hoặc scheme ở một route, hãy đặt trọn bộ proxy headers trong snippet dùng chung và include nhất quán ở các location cần proxy. Khi thêm một directive mới, kiểm tra cấu hình hợp nhất bằng **nginx -T**.

## 4. Chuẩn hóa forwarded headers và trust boundary

Forwarded headers cho ứng dụng biết thông tin request trước khi đi qua proxy. Chúng chỉ có ý nghĩa bảo mật khi ứng dụng biết proxy nào được phép cung cấp chúng.

### 4.1. Bộ header thường dùng

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

- **Host:** hostname mà ứng dụng nhận như host của request.
- **X-Real-IP:** địa chỉ client mà Nginx hiện xác định.
- **X-Forwarded-For:** chuỗi địa chỉ qua các proxy.
- **X-Forwarded-Host:** hostname công khai ban đầu.
- **X-Forwarded-Proto:** giao thức công khai ban đầu.

Ví dụ trên phù hợp khi Nginx trực tiếp kết thúc TLS và remote address phản ánh nguồn cần ghi nhận. Nếu Nginx đứng sau load balancer, cần điều chỉnh nguồn IP và proto theo cấu hình trust boundary.

### 4.2. Không tin header do client tự gửi

Client có thể gửi:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-For: 203.0.113.10
~~~

Nếu Nginx chuyển tiếp nguyên trạng mà không xác minh nguồn, ứng dụng có thể tạo URL tuyệt đối tới domain do client kiểm soát, coi request HTTP là HTTPS hoặc ghi nhận sai địa chỉ client.

Thiết kế an toàn:

1. Chỉ cho phép proxy/load balancer đã xác định kết nối tới listener nội bộ.
2. Ở edge proxy, xóa forwarded headers từ client rồi tạo lại giá trị chuẩn.
3. Nginx chỉ tin các giá trị từ upstream proxy nằm trong trust boundary.
4. Nginx gửi một bộ header nhất quán cho ứng dụng.
5. Ứng dụng chỉ bật trust proxy cho đúng hop hoặc dải địa chỉ proxy.
6. Kiểm tra Host theo allowlist ở Nginx và ứng dụng.

Không cấu hình trust proxy quá rộng chỉ để sửa redirect loop. Khi ứng dụng tin mọi proxy hoặc mọi forwarded header, client có thể giả mạo scheme, host và IP.

### 4.3. X-Forwarded-For và real IP là vấn đề riêng

Nếu Nginx đứng sau load balancer, **$remote_addr** thường là địa chỉ load balancer. Muốn lấy client IP, có thể dùng Real IP module với nguồn proxy đáng tin cậy:

~~~nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Dải mạng trong ví dụ phải thay bằng địa chỉ proxy thực tế. Không tin toàn bộ mạng private nếu trong đó còn workload không đáng tin. Việc cấu hình real IP không tự giải quyết X-Forwarded-Proto; cần xác minh và xử lý hai loại header riêng.

Trong ví dụ proxy phía sau load balancer, **$proxy_add_x_forwarded_for** nối địa chỉ **$remote_addr** vào chuỗi X-Forwarded-For nhận được. Nếu chưa cấu hình Real IP module, địa chỉ được nối thêm thường là địa chỉ load balancer; nếu đã cấu hình Real IP, nó có thể là địa chỉ client. Ứng dụng phải tin đúng chuỗi proxy và không tự chọn một phần tử theo giả định sai về số hop.

## 5. Cấu hình mẫu theo từng kiến trúc

### 5.1. Nginx kết thúc TLS và proxy HTTP tới ứng dụng

~~~nginx
upstream app_backend {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
~~~

Trong cấu hình này, Nginx nhận HTTPS trực tiếp ở port 443 nên **$scheme** là https. Ứng dụng nhận Host công khai và X-Forwarded-Proto=https dù kết nối nội bộ từ Nginx tới app dùng HTTP.

### 5.2. Load balancer kết thúc TLS, Nginx nhận HTTP nội bộ

Ví dụ sau giả định listener 8080 chỉ nhận kết nối từ load balancer đáng tin cậy; load balancer xóa header do client gửi và tự đặt X-Forwarded-Proto cùng X-Forwarded-Host:

~~~nginx
map $http_x_forwarded_proto $external_scheme {
    default $scheme;
    http    http;
    https   https;
}

upstream app_backend {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 10.0.0.10:8080;
    server_name app.example.com;

    if ($external_scheme = http) {
        return 301 https://app.example.com$request_uri;
    }

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Proto $external_scheme;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Ví dụ dùng một domain canonical và chỉ phục vụ HTTPS công khai. Directive **if** với **return** là cách sử dụng đơn giản để trả redirect; không nên mở rộng thành các nhánh rewrite phức tạp trong location.

Chỉ dùng cấu hình này khi listener nội bộ được firewall/security group/NetworkPolicy giới hạn cho load balancer. Nếu client có thể truy cập trực tiếp listener và tự gửi X-Forwarded-Proto=https, biến **$external_scheme** có thể bị giả mạo. Nếu load balancer không ghi forwarded proto, hãy sửa cấu hình edge trước khi tin giá trị đó.

### 5.3. Nginx nhận traffic từ nhiều hostname

Nếu nhiều hostname được phép, khai báo server block riêng và từ chối Host không nằm trong danh sách. Ví dụ với một domain chính và một alias trên HTTP:

~~~nginx
server {
    listen 80;
    server_name www.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80 default_server;
    server_name _;
    return 444;
}
~~~

Với HTTPS, tạo server block tương ứng và cấp certificate hợp lệ cho từng hostname alias vì TLS handshake xảy ra trước HTTP redirect. Dùng default server để xử lý Host không được khai báo; không phản chiếu hostname tùy ý của client vào Location.

## 6. Phân biệt redirect do Nginx và redirect do ứng dụng

Một chuỗi redirect có thể được tạo bởi nhiều lớp. Phải xác định response 301/302/307/308 đến từ đâu trước khi sửa.

### 6.1. Redirect do Nginx tạo

Các cấu hình như:

~~~nginx
return 301 https://app.example.com$request_uri;
rewrite ^ https://app.example.com$request_uri permanent;
~~~

hoặc redirect trong server block có thể tạo Location trước khi request tới upstream.

Kiểm tra:

- server_name và listener đã chọn.
- HTTP/HTTPS của kết nối tới Nginx.
- Điều kiện redirect.
- Host và port trong Location.
- Có load balancer phía trước kết thúc TLS không.
- Có hai lớp cùng redirect scheme hoặc canonical host không.

Nếu TLS kết thúc tại load balancer, redirect ở Nginx dựa trên **$scheme** có thể luôn cho rằng request là HTTP. Cần dùng forwarded proto đã xác thực hoặc để load balancer quản lý redirect.

### 6.2. Redirect do ứng dụng tạo

Ứng dụng thường redirect khi:

- Request không được xem là secure.
- Host không nằm trong danh sách allowed hosts.
- URL công khai/canonical base URL được cấu hình sai.
- Session cookie không được gửi lại.
- Authentication middleware không nhận diện session.
- Route yêu cầu slash cuối hoặc domain canonical.
- Callback URL của SSO không khớp scheme/host đã đăng ký.

Nếu ứng dụng tạo **Location: http://app.internal:8080/login**, hãy kiểm tra cấu hình public URL, forwarded headers và trusted proxy. Sửa nơi tạo URL để ứng dụng biết endpoint công khai, thay vì viết lại mọi response bằng Nginx.

### 6.3. proxy_redirect làm gì?

**proxy_redirect** sửa các header **Location** và **Refresh** trong response từ upstream theo quy tắc được cấu hình. Nó không thay đổi Host hoặc scheme của request gửi tới ứng dụng.

Ví dụ ứng dụng cũ trả:

~~~http
Location: http://app.internal:8080/login
~~~

Có thể dùng một quy tắc cụ thể:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_redirect http://app.internal:8080/ https://app.example.com/;
}
~~~

Đây là giải pháp tương thích cho ứng dụng không thể cấu hình public URL ngay. Ưu tiên sửa ứng dụng để tự sinh Location đúng. Dùng **proxy_redirect off** chỉ khi đã xác nhận upstream luôn tạo URL đúng và không cần Nginx viết lại Location.

Không dùng proxy_redirect để che việc ứng dụng nhận sai X-Forwarded-Proto hoặc Host; những URL khác như link trong HTML, email, JSON hoặc cookie vẫn có thể sai.

## 7. Hostname sai, canonical domain và lựa chọn virtual host

### 7.1. Host và SNI có thể không khớp

Với HTTPS, TLS handshake sử dụng SNI để client chỉ định hostname trước khi gửi HTTP request. Sau đó HTTP Host header có thể chọn virtual host ở tầng HTTP. Nếu SNI và Host không khớp, Nginx có thể chọn certificate hoặc server block khác với mong đợi.

Kiểm tra:

- server_name của từng virtual host.
- Certificate SAN/CN phù hợp hostname.
- SNI từ client.
- Host header sau TLS handshake.
- Default server của địa chỉ/port.
- Load balancer có giữ Host hay thay bằng hostname nội bộ không.

### 7.2. Dùng hostname canonical cố định

Ví dụ, ứng dụng chỉ có domain chính **app.example.com**. Tất cả alias nên chuyển về domain này:

~~~nginx
server {
    listen 80;
    server_name www.example.com app.example.com;
    return 301 https://app.example.com$request_uri;
}
~~~

Nếu server block này nhận cả app.example.com trên port 80, redirect là đúng. Với HTTPS, cần server block và certificate tương ứng cho các alias. Không redirect một hostname chưa được kiểm soát tới domain được lấy trực tiếp từ header Host.

### 7.3. Host allowlist ở ứng dụng

Nhiều framework có thiết lập allowed hosts hoặc trusted hosts. Hãy liệt kê domain hợp lệ rõ ràng. Nginx server_name chọn virtual host, nhưng không thay thế validation ở ứng dụng nếu ứng dụng có thể được truy cập qua đường khác.

Khi ứng dụng tạo link reset password, callback SSO hoặc absolute URL, hostname phải đến từ cấu hình canonical hoặc một Host đã được xác thực. Nếu lấy từ Host header tùy ý, có thể tạo password reset link trỏ tới domain của kẻ tấn công.

## 8. Redirect loop do cookie và session

Không phải mọi vòng lặp login đều do HTTP/HTTPS. Một ứng dụng có thể redirect về trang đăng nhập vì browser không gửi session cookie ở request tiếp theo.

Kiểm tra thuộc tính cookie:

- **Domain:** cookie có được gửi tới hostname đang dùng không?
- **Path:** cookie có phạm vi path bao phủ route cần thiết không?
- **Secure:** browser chỉ gửi cookie Secure qua HTTPS; ứng dụng có nhận diện đúng request ngoài là HTTPS để đặt thuộc tính này không?
- **SameSite:** cookie có được gửi trong luồng điều hướng cross-site của SSO hay không?
- **Expires/Max-Age:** cookie có bị hết hạn hoặc bị ghi đè ngay sau khi phát hành không?
- **Duplicate cookie:** cùng tên nhưng khác Domain/Path có gây ứng dụng đọc nhầm giá trị không?

Khi TLS kết thúc ở proxy, ứng dụng cần tin đúng forwarded proto để xác định request secure. Nếu không, framework có thể không đặt Secure cookie hoặc tạo redirect sai. Tuy nhiên, không tắt Secure hoặc hạ SameSite chỉ để làm login loop biến mất; phải sửa nhận diện proxy và cấu hình cookie theo luồng đăng nhập thực tế.

Dùng browser developer tools để xem cookie có được đặt và gửi lại không. Không sao chép giá trị session hoặc token vào ticket/log.

## 9. Chẩn đoán chuỗi redirect

### 9.1. Quan sát từng response Location

Dùng curl để xem response đầu tiên mà không tự theo redirect:

~~~bash
curl -sS -D - -o /dev/null --max-redirs 0 \
  https://app.example.com/login
~~~

Theo dõi toàn bộ chuỗi:

~~~bash
curl -sS -L -D - -o /dev/null --max-redirs 10 \
  https://app.example.com/login
~~~

Kiểm tra mỗi response:

- Status 301, 302, 303, 307 hoặc 308.
- Header Location.
- Hostname, scheme, port và path của URL kế tiếp.
- Có lặp lại cùng một URL không?
- Có đổi giữa HTTP và HTTPS không?
- Có đổi giữa www và domain chính không?
- Có chuyển qua lại giữa login và callback không?

Dùng GET như ví dụ vì HEAD có thể đi theo nhánh xử lý khác với request thực tế. Nếu lỗi chỉ xảy ra sau đăng nhập, cần tái hiện bằng browser profile thử nghiệm có session cookie giả hoặc tài khoản test được cấp phép.

### 9.2. So sánh public edge với Nginx origin

Nếu Nginx trực tiếp kết thúc TLS, có thể thử origin bằng --resolve để giữ hostname và SNI:

~~~bash
curl -sS -D - -o /dev/null \
  --resolve app.example.com:443:203.0.113.20 \
  https://app.example.com/login
~~~

Địa chỉ IP trong ví dụ là placeholder. Dùng IP origin trong staging hoặc môi trường được phép. Không bỏ qua TLS verification trong bài kiểm tra bình thường.

Nếu load balancer kết thúc TLS và Nginx chỉ nhận HTTP nội bộ, thử từ mạng kiểm thử được tin cậy với Host và forwarded proto mà load balancer thực sự gửi. Không mở listener nội bộ ra Internet để thực hiện phép thử.

### 9.3. Dùng browser developer tools

Trong tab Network:

1. Bật Preserve log để giữ lại toàn bộ request trong chuỗi redirect.
2. Xem status và Location của từng response.
3. Kiểm tra request URL có đổi scheme/host/port không.
4. Kiểm tra Cookie request có chứa session cookie không.
5. Kiểm tra Set-Cookie response có Domain, Path, Secure và SameSite phù hợp không.
6. Ghi request ID và đối chiếu server log.

Browser có thể áp dụng HSTS hoặc lưu permanent redirect. Một lần redirect 301 trước đó có thể ảnh hưởng những lần thử tiếp theo. Dùng profile thử nghiệm mới hoặc xóa riêng dữ liệu site trong môi trường thử nghiệm để phân biệt cache phía browser với redirect server.

HSTS có thể tự nâng HTTP lên HTTPS trong browser trước khi request HTTP được gửi ra mạng. Khi đó Nginx không nhất thiết ghi nhận một request HTTP rồi redirect. So sánh với curl và browser profile sạch để xác định nguồn thay đổi scheme.

## 10. Logging để biết ứng dụng nhận gì và Nginx trả gì

Một log chẩn đoán nên ghi scheme, host, server block, forwarded proto/host và Location do Nginx gửi hoặc upstream trả. Không ghi Authorization hay Cookie.

Ví dụ:

~~~nginx
log_format redirect_diag escape=json
    '{"time":"$time_iso8601",'
    '"request_id":"$request_id",'
    '"host":"$host",'
    '"http_host":"$http_host",'
    '"server_name":"$server_name",'
    '"scheme":"$scheme",'
    '"forwarded_proto":"$http_x_forwarded_proto",'
    '"forwarded_host":"$http_x_forwarded_host",'
    '"status":"$status",'
    '"location":"$sent_http_location",'
    '"upstream_location":"$upstream_http_location",'
    '"upstream_addr":"$upstream_addr",'
    '"upstream_status":"$upstream_status",'
    '"uri":"$uri"}';

access_log /var/log/nginx/redirect-diag.log redirect_diag;
~~~

Các trường hữu ích:

- **scheme:** giao thức của chặng client/proxy kết nối tới Nginx.
- **forwarded_proto:** giao thức mà hop trước khai báo.
- **host/http_host:** hostname Nginx nhận diện và Host header gốc.
- **server_name:** server block được chọn.
- **location:** Location Nginx gửi về client.
- **upstream_location:** Location upstream gửi về Nginx.
- **upstream_status/address:** upstream nào trả response và status nào.
- **request_id:** mã để đối chiếu các log liên quan.

Dùng **escape=json** để escape giá trị khi ghi JSON. URI được chọn là **$uri** để tránh ghi query string có thể chứa token hoặc dữ liệu cá nhân. Nếu cần kiểm tra query, dùng dữ liệu giả trong staging.

Nếu **upstream_location** có giá trị nhưng **location** khác, hãy kiểm tra proxy_redirect hoặc một tầng rewrite response. Nếu cả hai cùng trỏ về URL sai, cần sửa upstream/app hoặc forwarded headers.

## 11. Cấu hình ứng dụng để tin đúng proxy

Nginx có thể gửi forwarded headers chính xác nhưng ứng dụng vẫn bỏ qua chúng nếu chưa bật trust proxy. Mỗi framework có cách cấu hình riêng.

Ví dụ với Express:

~~~javascript
// Chỉ tin một hop proxy nếu kiến trúc thực tế có đúng một proxy tin cậy.
app.set('trust proxy', 1);
~~~

Không đặt trust proxy thành true một cách tùy tiện nếu ứng dụng có thể nhận kết nối trực tiếp từ client hoặc qua số hop không cố định. Cấu hình số hop hoặc dải IP phải phản ánh đúng mạng triển khai.

Với Django, thiết lập thường dùng khi proxy TLS kết thúc phía trước:

~~~python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
ALLOWED_HOSTS = ["app.example.com"]
~~~

Ứng dụng chỉ nên tin header này khi request tới từ proxy được kiểm soát và proxy luôn ghi đè giá trị đầu vào. Cần kiểm tra thêm cấu hình host forwarding của framework nếu ứng dụng tạo absolute URL từ forwarded host.

Nếu Django cần dùng **X-Forwarded-Host** để xác định host công khai, có thể cần bật **USE_X_FORWARDED_HOST = True** cùng với **ALLOWED_HOSTS** chặt chẽ. Chỉ bật khi proxy đáng tin cậy ghi đè header này; nếu không, Host do client giả mạo có thể ảnh hưởng URL được tạo bởi ứng dụng.

Với framework khác, tìm thiết lập tương ứng cho:

- Trusted proxies hoặc proxy hop count.
- Secure request detection.
- Forwarded host.
- Allowed hosts.
- Public/base URL.
- Cookie Secure, SameSite và domain.

Không bật trust proxy trên toàn bộ mạng nếu chưa xác định nguồn request. Không để backend có thể bị truy cập trực tiếp từ client trong khi ứng dụng tin mọi forwarded headers.

## 12. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng $scheme khi TLS đã kết thúc ở load balancer | Nginx gửi X-Forwarded-Proto: http dù client dùng HTTPS | Dùng forwarded proto đã được LB xác thực |
| Không gửi X-Forwarded-Proto | App nghĩ request là HTTP và redirect sang HTTPS lặp lại | Chuyển tiếp scheme công khai và bật trust proxy đúng cách |
| Tin X-Forwarded-Proto do client gửi | Client có thể giả mạo scheme | Edge proxy xóa và ghi lại header; giới hạn nguồn vào Nginx |
| Không gửi Host công khai | App tạo redirect tới hostname nội bộ | Gửi Host/X-Forwarded-Host đúng hoặc cấu hình canonical URL |
| Dùng $http_host không kiểm soát | Có thể phản chiếu hostname/port tùy ý | Dùng $host, Host cố định hoặc allowlist |
| Nhiều lớp cùng redirect HTTPS | Tạo chuỗi redirect lặp hoặc điều kiện mâu thuẫn | Chỉ định một lớp canonical redirect và chia sẻ trạng thái scheme |
| www redirect sang apex nhưng app redirect ngược lại | Vòng lặp hostname | Thống nhất canonical domain trong DNS, Nginx và app |
| App không trust proxy | Secure cookie hoặc absolute URL được tạo sai | Cấu hình trusted proxy theo hop/IP thực tế |
| proxy_set_header khai báo rời ở location | Các header cấp trên có thể không được kế thừa | Include trọn bộ proxy headers nhất quán |
| Sửa bằng proxy_redirect quá rộng | Che lỗi nguồn và có thể làm hỏng Location hợp lệ | Sửa public URL/forwarded headers; chỉ rewrite rule cụ thể khi cần |
| Cookie Secure/Domain/Path không phù hợp | Session không được gửi lại, login loop | Kiểm tra Set-Cookie và browser request |
| Browser giữ 301/HSTS cũ | Kết quả thử nghiệm không phản ánh cấu hình hiện tại | Dùng curl hoặc browser profile thử nghiệm sạch |

## 13. Quy trình xử lý sự cố theo thứ tự

Khi nhận báo cáo “too many redirects” hoặc URL trả về sai domain/protocol:

1. Thu thập URL ban đầu, browser, thời điểm, request ID và môi trường.
2. Dùng curl theo redirect để ghi lại từng status và Location.
3. Xác định hop TLS kết thúc: CDN, load balancer, Nginx hay ứng dụng.
4. Vẽ giao thức và hostname trên từng chặng.
5. Đối chiếu $scheme, $host, $server_name và forwarded headers trong Nginx log.
6. Xác định response redirect được tạo bởi Nginx hay upstream.
7. Kiểm tra Host, X-Forwarded-Host, X-Forwarded-Proto và port mà app nhận.
8. Kiểm tra trust proxy, allowed hosts và public/base URL của framework.
9. Kiểm tra cookie session có được đặt và gửi lại qua domain/protocol hiện tại không.
10. Kiểm tra proxy_redirect và các redirect rule ở LB, Nginx, app.
11. Sửa một lớp tại một thời điểm trong staging.
12. Kiểm tra cả HTTP/HTTPS, domain chính/alias, đăng nhập/SSO và route API.
13. Sau triển khai, theo dõi redirect count, 3xx, request ID và log ở từng hop.

## 14. Bài thực hành: sửa redirect loop khi TLS kết thúc tại load balancer

**Tình huống:** Client truy cập **https://app.example.com**. Load balancer kết thúc TLS rồi chuyển HTTP tới Nginx ở port nội bộ 8080. Nginx proxy HTTP tới ứng dụng. Ứng dụng liên tục redirect sang HTTPS vì nghĩ request ban đầu là HTTP.

**Thực hiện:**

1. Ghi sơ đồ kết nối và xác nhận TLS kết thúc ở load balancer.
2. Xác nhận load balancer xóa X-Forwarded-Proto từ client và tự đặt giá trị https cho request ngoài HTTPS.
3. Giới hạn listener 8080 của Nginx chỉ nhận từ load balancer.
4. Cấu hình Nginx đọc forwarded proto từ load balancer đã tin cậy.
5. Chuyển tiếp Host, X-Forwarded-Host, X-Forwarded-Proto và X-Forwarded-Port đúng giá trị công khai.
6. Cấu hình ứng dụng chỉ trust proxy tương ứng với mạng/hop thực tế.
7. Đặt canonical public URL và allowed host là app.example.com.
8. Gửi request qua load balancer và kiểm tra ứng dụng nhận scheme https, host app.example.com.
9. Dùng curl -L để xác nhận chuỗi redirect kết thúc tại trang đích, không lặp lại.
10. Kiểm tra Set-Cookie có thuộc tính Secure, Domain, Path và SameSite phù hợp.
11. Thử HTTP ngoài để xác nhận redirect sang HTTPS chỉ xảy ra một lần.
12. Kiểm tra log Nginx và ứng dụng để xác nhận forwarded headers không bị giả mạo từ client.

Ví dụ cấu hình Nginx trong môi trường staging:

~~~nginx
map $http_x_forwarded_proto $external_scheme {
    default $scheme;
    http    http;
    https   https;
}

upstream app_backend {
    server 10.0.0.21:8080;
}

server {
    listen 10.0.0.10:8080;
    server_name app.example.com;

    if ($external_scheme = http) {
        return 301 https://app.example.com$request_uri;
    }

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Proto $external_scheme;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Ví dụ giả định load balancer luôn ghi đè X-Forwarded-Proto, chỉ gửi http hoặc https, và là nguồn duy nhất được phép kết nối tới listener. Nếu các điều kiện này không đúng, không dùng forwarded header làm cơ sở redirect cho tới khi trust boundary được sửa.

**Tiêu chí hoàn thành:**

- Xác định được TLS kết thúc ở thành phần nào.
- Giải thích được vì sao $scheme có thể khác giao thức client sử dụng.
- Phân biệt được $host, $http_host, $server_name và forwarded host.
- Cấu hình được Host và X-Forwarded-Proto đúng cho ứng dụng.
- Chỉ tin forwarded headers từ proxy đã xác thực.
- Phân biệt redirect do Nginx với redirect do upstream.
- Hiểu vai trò và giới hạn của proxy_redirect.
- Kiểm tra được cookie/session khi login redirect lặp.
- Dùng curl và log để lần theo từng response Location.
- Kiểm thử được canonical domain, HTTP/HTTPS và đăng nhập sau khi sửa.

## 15. Câu hỏi tự kiểm tra

1. Vì sao Nginx có thể thấy $scheme là http trong khi client dùng HTTPS?
2. Vòng lặp redirect xảy ra như thế nào khi TLS kết thúc tại load balancer?
3. Khác biệt giữa $host, $http_host và $server_name là gì?
4. Khi nào nên gửi X-Forwarded-Proto $scheme?
5. Khi nào cần chuyển tiếp $http_x_forwarded_proto từ load balancer?
6. Vì sao không được tin X-Forwarded-Proto do client Internet gửi?
7. Host và X-Forwarded-Host ảnh hưởng tới absolute URL trong ứng dụng ra sao?
8. proxy_redirect thay đổi phần nào của response và không thay đổi phần nào của request?
9. Vì sao một location khai báo proxy_set_header có thể làm mất header được kế thừa?
10. Cookie Secure, Domain, Path và SameSite có thể gây login loop như thế nào?
11. Làm thế nào phân biệt redirect do Nginx và redirect do ứng dụng?
12. Vì sao phải kiểm tra cả TLS SNI và HTTP Host khi điều tra domain sai?
13. Cần ghi những trường nào trong access log để điều tra redirect mà không lộ token/cookie?

Một redirect loop thường xuất phát từ việc các lớp proxy và ứng dụng không thống nhất hostname hoặc giao thức công khai. Hãy xác định TLS termination, chuẩn hóa forwarded headers ở trust boundary, cấu hình ứng dụng tin đúng proxy và chọn một nơi quản lý canonical redirect. Theo dõi từng response Location bằng curl, browser và log để xác nhận request cuối cùng đi tới đúng domain, đúng scheme và giữ được trạng thái đăng nhập.
