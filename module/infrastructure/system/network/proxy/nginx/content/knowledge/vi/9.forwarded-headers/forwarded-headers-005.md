# Nối chuỗi địa chỉ bằng $proxy_add_x_forwarded_for và xác định ranh giới tin cậy

## 1. Vấn đề: Nginx nhìn thấy IP nào khi đứng sau proxy?

Trong module **NETWORK_PROXY_NGINX**, Nginx được cấu hình làm web server và reverse proxy, xử lý virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trong kiến trúc có nhiều proxy, **xác định IP gốc của client** là một vấn đề quan trọng vì các ứng dụng và hệ thống vận hành có thể dùng nó để ghi log, giới hạn request, phân tích sự cố hoặc ra quyết định bảo mật.

Xét chuỗi kết nối:

~~~text
Client 198.51.100.24
   |
   | HTTP/HTTPS
   v
Edge proxy 10.20.0.10
   |
   | HTTP
   v
Internal proxy 10.20.0.11
   |
   | HTTP
   v
Backend ứng dụng 10.20.0.30
~~~

Đối với **internal proxy**, kết nối TCP trực tiếp đến từ **10.20.0.10**, không phải từ **198.51.100.24**. Đối với backend, peer TCP trực tiếp có thể là **10.20.0.11**. Muốn truyền ngữ cảnh về các hop trước đó, những reverse proxy thường dùng header **X-Forwarded-For** (XFF).

Ví dụ backend nhận:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 198.51.100.24, 10.20.0.10
X-Forwarded-Proto: https
~~~

Header trên biểu diễn một **chuỗi địa chỉ được báo cáo**. Nó không tự chứng minh các địa chỉ là chính xác. Client có thể tự gửi header X-Forwarded-For; chỉ proxy có chính sách tin cậy và kiểm soát nguồn dữ liệu thích hợp mới có thể dùng các hop trong chuỗi một cách an toàn.

**Thông điệp trọng tâm:** **$proxy_add_x_forwarded_for** giúp **nối chuỗi**; việc **xác định IP đáng tin cậy** là một bước khác, dựa trên nguồn kết nối, các proxy được tin cậy và cấu hình xử lý real IP.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của **$remote_addr**, **$http_x_forwarded_for**, **$proxy_add_x_forwarded_for** và **$realip_remote_addr**.
- Dự đoán chuỗi XFF sau một hoặc nhiều hop Nginx.
- Xác định ranh giới tin cậy giữa client, edge proxy, internal proxy và backend.
- Biết khi nào nên **ghi đè** XFF và khi nào nên **nối thêm** bằng **$proxy_add_x_forwarded_for**.
- Sử dụng **set_real_ip_from**, **real_ip_header** và **real_ip_recursive** đúng mục đích.
- Hiểu hậu quả của XFF giả mạo đối với access log, ACL, rate limit và hệ thống xác thực phía backend.
- Thực hành kiểm tra bằng cấu hình Nginx và curl, kể cả request cố tình gửi XFF sai.

## 2. Phân biệt IP của kết nối và thông tin trong HTTP header

Mỗi kết nối TCP có một địa chỉ peer trực tiếp. Khi Nginx nhận kết nối, nó biết IP peer này từ lớp mạng. Ngược lại, các header HTTP là dữ liệu nằm trong request, có thể được client hoặc proxy trước đó cung cấp.

| Khái niệm | Ví dụ tại internal proxy | Ý nghĩa |
| --- | --- | --- |
| IP peer TCP | **10.20.0.10** | Địa chỉ của edge proxy đang kết nối tới internal proxy. |
| **$remote_addr** | **10.20.0.10** trước khi dùng RealIP | Địa chỉ client mà Nginx đang dùng; có thể bị module RealIP điều chỉnh theo cấu hình. |
| **$http_x_forwarded_for** | **198.51.100.24** | Giá trị header X-Forwarded-For mà internal proxy nhận được. |
| **$proxy_add_x_forwarded_for** | **198.51.100.24, 10.20.0.10** | Chuỗi XFF nhận được và địa chỉ **$remote_addr** hiện tại được nối thêm. |
| IP thật theo chính sách tin cậy | Có thể là **198.51.100.24** | Kết quả suy ra từ topology và các proxy được xác thực là đáng tin, không chỉ từ chuỗi header. |

Bảng giả định edge proxy đã ghi XFF đúng và internal proxy **chưa bật RealIP để thay đổi $remote_addr**.

**X-Forwarded-For không phải địa chỉ TCP peer.** Một client có thể gửi:

~~~http
GET / HTTP/1.1
Host: shop.example.test
X-Forwarded-For: 1.2.3.4
~~~

Dù IP kết nối thực của client là **198.51.100.24**, chuỗi **1.2.3.4** vẫn xuất hiện trong header nếu edge proxy không xóa hoặc thay thế nó. Vì vậy, không lấy địa chỉ đầu tiên của XFF làm IP gốc một cách vô điều kiện.

## 3. $proxy_add_x_forwarded_for thực sự nối những gì?

Nginx cung cấp các biến liên quan:

| Biến Nginx | Ý nghĩa | Chú ý |
| --- | --- | --- |
| **$remote_addr** | Địa chỉ client theo góc nhìn hiện tại của Nginx | Ban đầu là peer kết nối; có thể bị module RealIP thay đổi nếu nguồn được tin cậy. |
| **$http_x_forwarded_for** | Giá trị header XFF mà Nginx nhận được | Đây là đầu vào HTTP, **không mặc nhiên đáng tin**. |
| **$proxy_add_x_forwarded_for** | XFF đầu vào cộng thêm **$remote_addr** | Tiện lợi cho proxy nối tầng; **không lọc** địa chỉ giả mạo. |
| **$realip_remote_addr** | Địa chỉ peer ban đầu trước khi RealIP thay đổi địa chỉ client | Hữu ích khi module RealIP đã thay **$remote_addr**. |
| **$http_x_real_ip** | Giá trị header X-Real-IP nhận được, nếu có | Cũng là dữ liệu header, không đáng tin nếu nguồn kết nối không được tin cậy. |
| **$proxy_protocol_addr** | Địa chỉ được khai báo trong PROXY protocol, nếu sử dụng | Không phải XFF; chỉ được tin nếu endpoint cung cấp PROXY protocol đáng tin. |

Giá trị của **$proxy_add_x_forwarded_for** có thể hình dung:

~~~text
Nếu không có header X-Forwarded-For đầu vào:
    $proxy_add_x_forwarded_for = $remote_addr

Nếu có header X-Forwarded-For đầu vào:
    $proxy_add_x_forwarded_for = $http_x_forwarded_for + ", " + $remote_addr
~~~

Ví dụ khi **$remote_addr = 10.20.0.10**:

| Header XFF nhận được | $proxy_add_x_forwarded_for |
| --- | --- |
| Không có | **10.20.0.10** |
| **198.51.100.24** | **198.51.100.24, 10.20.0.10** |
| **198.51.100.24, 10.20.0.9** | **198.51.100.24, 10.20.0.9, 10.20.0.10** |
| **1.2.3.4** do client giả mạo | **1.2.3.4, 10.20.0.10** |

Hàng cuối là cảnh báo: Nginx vẫn nối địa chỉ mới sau **1.2.3.4**. Phép nối không cung cấp tính xác thực của địa chỉ ở đầu chuỗi.

Cách dùng phổ biến trong reverse proxy:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**proxy_set_header** là hành động ghi một header vào request gửi sang backend. **$proxy_add_x_forwarded_for** chỉ tính **giá trị** của header đó.

## 4. Dòng chảy qua nhiều proxy: đọc chuỗi từ trái sang phải, đánh giá tin cậy từ phải sang trái

~~~mermaid
sequenceDiagram
    participant C as Client 198.51.100.24
    participant E as Edge 10.20.0.10
    participant I as Internal 10.20.0.11
    participant B as Backend 10.20.0.30
    C->>E: GET /api/ (không có XFF)
    Note over E: Ghi đè XFF = IP peer 198.51.100.24
    E->>I: XFF: 198.51.100.24
    Note over I: Nối $remote_addr = 10.20.0.10
    I->>B: XFF: 198.51.100.24, 10.20.0.10
    B-->>I: HTTP response
    I-->>E: HTTP response
    E-->>C: HTTP response
~~~

Trong chuỗi thông thường, các proxy đáng tin cậy **nối địa chỉ peer mà chúng thực sự nhìn thấy** vào cuối header. Vì vậy, thứ tự ở XFF thường đi từ địa chỉ client gốc ở bên trái đến các hop gần backend hơn ở bên phải.

Nhưng thứ tự đó **chỉ là cách trình bày**. Khi xác định địa chỉ client đáng tin, ta cần biết:

1. **Peer trực tiếp** có phải là proxy được phép gửi thông tin forwarded không?
2. Proxy đó có tuân theo chính sách **xóa, ghi đè hoặc nối** XFF hay không?
3. Những hop đứng bên phải trong XFF có thuộc danh sách proxy tin cậy không?
4. Địa chỉ nào là **địa chỉ không đáng tin đầu tiên khi duyệt từ phải sang trái**, sau khi đã xác minh chuỗi proxy tin cậy?

**Ranh giới tin cậy** là điểm nơi dữ liệu do client hoặc mạng bên ngoài kiểm soát trở thành đầu vào của thành phần được tổ chức quản lý. Bất kỳ giá trị XFF nào đi qua ranh giới này mà chưa được xác minh/chuẩn hóa phải được xem là **không đáng tin**.

## 5. Tại edge proxy: ghi đè XFF do client gửi nếu không tin nguồn

Một edge proxy nhận kết nối trực tiếp từ Internet thường là nơi phù hợp để **loại bỏ XFF tùy ý do client khai báo**. Cấu hình minh họa:

~~~nginx
http {
    upstream internal_gateway {
        server 10.20.0.11:8080;
    }

    server {
        listen 443 ssl;
        server_name shop.example.test;

        ssl_certificate     /etc/nginx/tls/shop.crt;
        ssl_certificate_key /etc/nginx/tls/shop.key;

        location /api/ {
            proxy_set_header Host $host;

            # Edge chủ động GHI ĐÈ header không đáng tin từ client.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Real-IP       $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://internal_gateway;
        }
    }
}
~~~

Giả định đây là **điểm đầu tiên do tổ chức kiểm soát** trên đường đi request và **$remote_addr** chưa bị thay bởi một cấu hình RealIP tin nhầm dữ liệu bên ngoài.

Nếu client có IP **198.51.100.24** nhưng tự gửi:

~~~http
X-Forwarded-For: 1.2.3.4
~~~

edge vẫn gửi xuống internal gateway:

~~~http
X-Forwarded-For: 198.51.100.24
~~~

Vì ở edge, cấu hình sử dụng **$remote_addr**, không dùng **$proxy_add_x_forwarded_for**. Điều này loại giá trị **1.2.3.4** khỏi XFF khi đi xuống hop kế tiếp.

**Không có nghĩa** chỉ cần một dòng cấu hình là mọi hệ thống đều an toàn. Nếu trước edge Nginx còn có CDN hoặc load balancer đáng tin, **$remote_addr** có thể là IP của CDN/LB. Khi đó phải thiết kế ranh giới ở lớp ngoài cùng, kiểm tra IP nguồn của CDN/LB và cấu hình RealIP hoặc cơ chế được hỗ trợ trước khi tạo header chuẩn hóa.

### 5.1. Vì sao edge không nên nối mù quáng?

Nếu ở edge dùng:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

client giả mạo:

~~~http
X-Forwarded-For: 1.2.3.4
~~~

thì edge có thể chuyển xuống:

~~~http
X-Forwarded-For: 1.2.3.4, 198.51.100.24
~~~

Ứng dụng backend nào **lấy phần tử đầu tiên làm IP client** sẽ nhầm **1.2.3.4** là địa chỉ thật. Từ đó có thể làm sai rate limit, log, phân tích địa lý hoặc chính sách chống lạm dụng.

Vì vậy:

- **Edge nhận traffic không đáng tin:** thường nên **ghi đè** bằng IP peer đã xác minh, hoặc thực hiện chuẩn hóa theo hợp đồng tin cậy với CDN/LB phía trước.
- **Proxy nội bộ nhận từ edge đáng tin:** có thể **nối thêm** để bảo toàn đường đi qua các hop được kiểm soát.
- **Backend:** phải có quy tắc xác thực hop và trích IP phù hợp, không chỉ tách chuỗi lấy phần tử bên trái.

## 6. Tại proxy nội bộ: nối chuỗi đúng ngữ cảnh

Một internal proxy nhận request chỉ từ **edge proxy đáng tin** có thể nối thêm peer mà nó nhìn thấy:

~~~nginx
http {
    upstream orders_backend {
        server 10.20.0.30:3000;
    }

    server {
        listen 10.20.0.11:8080;
        server_name internal-gateway;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

            proxy_pass http://orders_backend;
        }
    }
}
~~~

Giả sử internal proxy nhận:

~~~text
TCP peer:              10.20.0.10
Header XFF đầu vào:    198.51.100.24
$remote_addr:          10.20.0.10
~~~

Backend sẽ nhận:

~~~http
X-Forwarded-For: 198.51.100.24, 10.20.0.10
~~~

Ví dụ này chỉ an toàn khi **các request tới internal proxy bị giới hạn đến từ edge proxy đáng tin**. Nếu client ngoài Internet có thể trực tiếp truy cập cổng **8080**, nó có thể tự gửi XFF giả rồi internal proxy tiếp tục nối thêm, tạo một chuỗi trông có vẻ hợp lệ.

Bên cạnh cấu hình Nginx, cần bảo vệ đường đi bằng security group, firewall, mạng riêng, cơ chế định danh giữa dịch vụ hoặc ACL thích hợp. **Chỉ đặt server_name không phải cơ chế xác thực peer.**

### 6.1. X-Forwarded-Proto cũng có ranh giới tin cậy

Trong ví dụ, **$http_x_forwarded_proto** là giá trị header mà internal proxy nhận được. Nếu client có thể chạm trực tiếp internal proxy, header đó cũng có thể bị giả mạo. Tương tự với **X-Forwarded-Host**, **X-Real-IP** hoặc header tự định nghĩa để báo danh tính.

Nếu ứng dụng dùng **X-Forwarded-Proto** để đánh dấu cookie Secure hoặc tạo redirect HTTPS, hãy bảo đảm nó chỉ đến từ proxy được tin cậy và được chuẩn hóa ở ranh giới phù hợp. **$scheme** tại internal proxy có thể là **http**, dù client đã dùng HTTPS tới edge; thay thế một cách máy móc cũng có thể làm mất ngữ cảnh gốc.

## 7. Khi bật RealIP: $remote_addr không nhất thiết còn là IP peer TCP

Nginx có module **ngx_http_realip_module** hỗ trợ thay đổi địa chỉ client theo thông tin được cung cấp từ những nguồn **được cấu hình là tin cậy**. Ba chỉ thị cốt lõi:

- **set_real_ip_from**: danh sách IP, CIDR hoặc nguồn được chấp nhận làm proxy cung cấp địa chỉ gốc.
- **real_ip_header**: chỉ định nguồn dữ liệu, thường là **X-Forwarded-For** hoặc **X-Real-IP**.
- **real_ip_recursive**: quyết định cách tìm địa chỉ phù hợp khi có nhiều hop đáng tin.

Ví dụ internal Nginx nhận kết nối từ hai proxy đã được quản trị:

~~~nginx
http {
    # Chỉ tin hai địa chỉ proxy xác định; đây là IP ví dụ.
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;

        location = /whoami {
            default_type text/plain;
            return 200 "effective=$remote_addr; peer_before_realip=$realip_remote_addr; incoming_xff=$http_x_forwarded_for\n";
        }
    }
}
~~~

Ở đây, các địa chỉ **10.20.0.10** và **10.20.0.11** chỉ nên có trong danh sách tin cậy nếu chúng thực sự là các proxy mà bạn kiểm soát. Khi triển khai thật, chỉ khai báo đúng IP/CIDR của proxy cần tin, không mở rộng mặc định ra tất cả mạng riêng.

### 7.1. real_ip_recursive on và off khác nhau thế nào?

Giả sử Nginx nhận:

~~~text
Kết nối TCP đến từ:   10.20.0.11
Header XFF:          198.51.100.24, 10.20.0.10

Danh sách proxy tin cậy:
  10.20.0.10
  10.20.0.11
~~~

Trong điều kiện nguồn trực tiếp **10.20.0.11** được tin cậy:

| Cấu hình | Địa chỉ thay thế dùng cho **$remote_addr** | Diễn giải |
| --- | --- | --- |
| **real_ip_recursive off** | Thông thường là **10.20.0.10** | Dùng địa chỉ cuối cùng trong header XFF đã được chấp nhận. |
| **real_ip_recursive on** | **198.51.100.24** | Duyệt chuỗi để chọn địa chỉ **không thuộc các proxy tin cậy cuối cùng**. |

Với cấu hình **on**, **$realip_remote_addr** vẫn có thể cho biết peer kết nối ban đầu là **10.20.0.11**, còn **$remote_addr** là địa chỉ đã được thay thế.

Nên hiểu giá trị “IP gốc” theo **mô hình tin cậy và đường đi có kiểm soát**, chứ không phải kết luận tuyệt đối từ header. Một proxy bên ngoài không tuân chính sách ghi đè XFF có thể chuyển các địa chỉ giả ở bên trái; thuật toán duyệt đúng sẽ dừng ở địa chỉ không đáng tin gần nhất, thay vì tin mọi chuỗi còn lại.

### 7.2. Cảnh báo: bật RealIP có thể thay đổi kết quả $proxy_add_x_forwarded_for

Đây là một điểm tinh tế nhưng rất quan trọng.

Biến **$proxy_add_x_forwarded_for** nối header đầu vào với **$remote_addr hiện tại**. Nếu RealIP đã thay **$remote_addr** từ peer TCP thành địa chỉ client gốc, phép nối có thể thêm **IP client đã khôi phục**, không phải IP của hop TCP ngay trước.

Với ví dụ vừa nêu:

~~~text
TCP peer ban đầu:        10.20.0.11
XFF đầu vào:             198.51.100.24, 10.20.0.10
$remote_addr sau RealIP: 198.51.100.24
~~~

Khi đó **$proxy_add_x_forwarded_for** có thể tạo:

~~~text
198.51.100.24, 10.20.0.10, 198.51.100.24
~~~

Dòng cuối chứa **IP client xuất hiện lặp lại**. Điều đó không nhất thiết có nghĩa request đã quay qua client; nó là hệ quả dùng biến đã được RealIP thay thế để nối chuỗi.

**Không giả định cứ dùng $proxy_add_x_forwarded_for là mỗi phần tử mới đều tương ứng với một hop TCP thực.** Hãy thiết kế rõ mục tiêu:

- Muốn backend biết **client IP tin cậy**: có thể truyền một header đã chuẩn hóa tại ranh giới tin cậy và xác thực peer nhận.
- Muốn theo dõi **từng hop mạng**: cần quy tắc bổ sung/ghi đè rõ tại từng lớp, cùng log của từng proxy.
- Muốn dùng **$remote_addr** cho rate limit/ACL: phải hiểu RealIP có thay nó hay chưa và nguồn thay thế có đáng tin hay không.

## 8. Những cấu hình tin cậy sai và cách tấn công giả mạo IP

### 8.1. Tin tất cả địa chỉ nguồn

Ví dụ **không được dùng trên edge nhận request trực tiếp từ Internet**:

~~~nginx
# NGUY HIỂM nếu client bên ngoài có thể kết nối trực tiếp.
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

Khi đó một client bất kỳ có thể tự gửi XFF giả, và Nginx có thể coi giá trị đó là IP client thực sự. Cơ chế này làm sai **$remote_addr**, từ đó ảnh hưởng tất cả nơi sử dụng biến này.

Ngay cả việc tin toàn bộ dải mạng riêng lớn, chẳng hạn một vùng container hoặc VPC rất rộng, cũng có thể sai nếu trong đó có workload không đáng tin. **Chỉ tin những peer proxy thực sự được quyền xác nhận địa chỉ.**

### 8.2. Chỉ lấy địa chỉ đầu tiên của XFF

Giả sử client thực là **198.51.100.24** nhưng gửi header giả **1.2.3.4**, edge nối thêm IP client mà không ghi đè:

~~~text
X-Forwarded-For: 1.2.3.4, 198.51.100.24
~~~

Một ứng dụng đọc phần tử đầu tiên sẽ chọn **1.2.3.4** và có thể cấp sai quyền hoặc né rate limit. Khi parsing XFF, ứng dụng cần cấu hình danh sách proxy tin cậy và thuật toán xác định client dựa vào peer, không chỉ dựa vào vị trí cố định trong chuỗi.

Nếu ứng dụng backend tự xử lý XFF, phải cấu hình mức tin cậy của nó phù hợp với Nginx. Một cấu hình RealIP đúng ở Nginx **không bảo đảm** framework phía sau đã ngừng tin XFF tùy ý.

### 8.3. Cho phép bypass edge

Ngay cả khi edge đã ghi đè XFF đúng, một kẻ tấn công có thể bỏ qua edge nếu địa chỉ/cổng internal proxy hoặc backend vẫn công khai. Lúc ấy nó tự gửi XFF tới lớp vốn tin rằng mọi request đều đến từ edge.

Cần có **bảo vệ trên đường đi**, ví dụ ingress ACL, firewall, mạng nội bộ, network policy, xác thực giữa dịch vụ hoặc mTLS tùy kiến trúc. Header HTTP **không phải bằng chứng mật mã** về danh tính peer.

### 8.4. Giá trị XFF không phải lúc nào cũng là danh sách IP hợp lệ

XFF có thể chứa:

- Khoảng trắng hoặc các định dạng bất thường.
- Địa chỉ IPv4 và IPv6.
- Giá trị không phải IP hợp lệ hoặc nội dung do client kiểm soát.
- Nhiều giá trị do các hệ thống trung gian ghép khác nhau.

Do đó không nên tự viết một parser đơn giản kiểu “tách bằng dấu phẩy rồi lấy vị trí 0” để áp dụng quyết định bảo mật. Nếu dùng framework xử lý forwarded headers, kiểm tra cấu hình trusted proxies, địa chỉ/port nguồn, chuẩn hóa IPv6 và hành vi khi gặp đầu vào không hợp lệ.

## 9. XFF, X-Real-IP, Forwarded và PROXY protocol

| Cơ chế | Dữ liệu mang theo | Điểm cần chú ý |
| --- | --- | --- |
| **X-Forwarded-For** | Danh sách địa chỉ được các proxy báo cáo | Phổ biến, nhưng **không tự xác thực** và có thể chứa chuỗi do client tự thêm. |
| **X-Real-IP** | Thường là một địa chỉ client mà proxy báo cho backend | Không chuẩn hóa chuỗi nhiều hop; vẫn phải tin đúng peer gửi. |
| **Forwarded** | Header chuẩn hóa theo RFC 7239, có các tham số như **for**, **by**, **proto**, **host** | Cú pháp khác XFF; Nginx không mặc nhiên dùng nó để thay **$remote_addr** theo cách của module RealIP. |
| **PROXY protocol** | Metadata địa chỉ nguồn/đích ở đầu kết nối giữa các proxy hỗ trợ | Không phải header HTTP. Phải cấu hình cả sender và receiver, chỉ chấp nhận từ peer tin cậy. |

Ví dụ một header Forwarded:

~~~http
Forwarded: for=198.51.100.24;proto=https;host=shop.example.test
~~~

Đây là dữ liệu tương tự về mục đích, **không có nghĩa có thể tự động thay thế cú pháp cho XFF** trong **real_ip_header X-Forwarded-For**.

Nếu load balancer dùng **PROXY protocol**, Nginx cần cấu hình listener tiếp nhận thích hợp, ví dụ:

~~~nginx
server {
    listen 8443 ssl proxy_protocol;

    # Chỉ tin metadata PROXY protocol từ peer đã được kiểm soát.
    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location = /health {
        return 200 "ok";
    }
}
~~~

Ví dụ giả định PROXY sender nằm tại **10.20.0.10** và TLS certificate/key hợp lệ. **Client HTTP/TLS thông thường không thể kết nối đúng** vào listener này nếu không có bên trước gửi phần đầu PROXY protocol. Không bật **proxy_protocol** chỉ vì muốn sửa một lỗi XFF.

Việc chấp nhận PROXY protocol từ nguồn không đáng tin cũng có thể dẫn đến giả mạo IP. Hãy bảo vệ kết nối tới listener bằng lớp mạng và cấu hình tin cậy phù hợp.

## 10. Ảnh hưởng đến rate limit, access control và logging

### 10.1. Rate limit theo $binary_remote_addr

Nginx thường dùng **$binary_remote_addr** làm khóa cho giới hạn tốc độ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**$binary_remote_addr** là biểu diễn nhị phân của địa chỉ client Nginx đang dùng. Nếu chưa có RealIP và Nginx nằm sau một load balancer, mọi client có thể cùng mang địa chỉ LB, dẫn đến **rate limit gộp nhầm nhiều người dùng**. Nếu RealIP tin nhầm XFF giả, kẻ tấn công có thể thay đổi giá trị khóa để **né rate limit**.

Vì vậy thứ tự thiết kế nên là:

1. Xác định topology và peer nào được phép gửi thông tin IP client.
2. Cấu hình RealIP hoặc header chuẩn hóa ở ranh giới tin cậy.
3. Kiểm thử **$remote_addr** bằng request thật và request XFF giả.
4. Sau đó mới dựa vào địa chỉ đã xác minh cho **limit_req_zone**, **allow/deny**, phân tích bảo mật và các chính sách liên quan.

### 10.2. ACL và xác thực ứng dụng

~~~nginx
location /admin/ {
    allow 10.20.0.0/24;
    deny all;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Ví dụ chỉ minh họa cơ chế ACL dựa trên địa chỉ client mà Nginx đang dùng. **Nếu RealIP thay $remote_addr**, quyết định ACL cũng có thể bị ảnh hưởng. Cần xác định địa chỉ “client” mong muốn là proxy peer hay người dùng cuối và bảo đảm nguồn IP được kiểm soát.

Không dùng một header XFF chưa xác minh làm căn cứ duy nhất để cấp quyền quản trị. Xác thực người dùng và phân quyền ở ứng dụng vẫn cần được thực hiện độc lập với cơ chế nhận diện IP.

### 10.3. Logging phục vụ điều tra

Một format log hữu ích trong môi trường thử nghiệm:

~~~nginx
http {
    log_format forwarded_debug
        'peer_or_effective=$remote_addr '
        'peer_before_realip=$realip_remote_addr '
        'incoming_xff="$http_x_forwarded_for" '
        'request="$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status';

    access_log /var/log/nginx/forwarded-debug.log forwarded_debug;
}
~~~

Khi chưa bật RealIP, **$realip_remote_addr** có thể không có giá trị. Khi RealIP được dùng, ghi cả địa chỉ trước và sau thay thế giúp giải thích nguồn gốc quyết định.

**Lưu ý dữ liệu:** IP và XFF có thể được xem là dữ liệu cá nhân theo nhiều chính sách. Chỉ log thông tin cần thiết, đặt thời gian lưu và quyền truy cập phù hợp, tránh ghi token/cookie/Authorization cùng log chẩn đoán nếu không có yêu cầu hợp lệ.

## 11. Bài lab: mô phỏng ba hop và thử XFF giả mạo

Bài lab sau mô phỏng **edge Nginx → internal Nginx → backend echo** bằng ba HTTP listener trên **cùng một Nginx instance**. Nó nhằm quan sát phép nối chuỗi, không mô phỏng đầy đủ ranh giới mạng hoặc xác thực giữa những proxy trên các máy khác nhau.

Giả định Nginx có thể lắng nghe các cổng **8080**, **9080** và **9180** trên máy lab và không có tiến trình khác chiếm cổng.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format chain_debug
        'listen=$server_port peer=$remote_addr '
        'xff="$http_x_forwarded_for" '
        'request="$request" status=$status';

    # Hop 1: edge. Trong lab, client dùng 127.0.0.1 để kết nối.
    server {
        listen 127.0.0.1:8080;
        server_name edge.lab;
        access_log /var/log/nginx/edge-chain.log chain_debug;

        location = /whoami {
            proxy_set_header Host $host;

            # Loại bỏ XFF do client tự gửi.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_pass http://127.0.0.1:9080;
        }
    }

    # Hop 2: internal proxy. Không bật RealIP trong bài lab này.
    server {
        listen 127.0.0.1:9080;
        server_name internal.lab;
        access_log /var/log/nginx/internal-chain.log chain_debug;

        location = /whoami {
            proxy_set_header Host $host;

            # Nối peer hiện tại sau chuỗi từ edge.
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://127.0.0.1:9180;
        }
    }

    # Hop 3: backend echo mô phỏng bằng Nginx.
    server {
        listen 127.0.0.1:9180;
        server_name echo.lab;
        access_log /var/log/nginx/echo-chain.log chain_debug;

        location = /whoami {
            default_type text/plain;
            return 200 "received_xff=$http_x_forwarded_for; peer=$remote_addr\n";
        }
    }
}
~~~

Khi curl kết nối đến **127.0.0.1:8080**, edge thấy **$remote_addr = 127.0.0.1**. Cả edge, internal và backend đều chạy trên cùng loopback, nên chuỗi XFF ở backend thường có hai lần **127.0.0.1**. **Đây không phải lỗi:** hai địa chỉ này phản ánh phép thêm qua các hop ở môi trường lab dùng cùng IP nguồn.

### 11.1. Chạy thử

~~~bash
# Kiểm tra cấu hình trước khi reload.
sudo nginx -t

# Chỉ reload trong môi trường lab được phép khi kiểm tra thành công.
sudo nginx -s reload

# Request bình thường, không có XFF tự khai báo.
curl -i -H 'Host: edge.lab' \
  http://127.0.0.1:8080/whoami

# Request tự gửi XFF giả, nhằm kiểm tra edge có xóa giá trị này không.
curl -i -H 'Host: edge.lab' \
  -H 'X-Forwarded-For: 1.2.3.4' \
  http://127.0.0.1:8080/whoami
~~~

Kết quả phần body dự kiến ở cả hai request, trong điều kiện lab này:

~~~text
received_xff=127.0.0.1, 127.0.0.1; peer=127.0.0.1
~~~

Giá trị giả **1.2.3.4** không đi tới backend vì edge **ghi đè** header đầu vào. Dù client chỉ gửi một request, Nginx đã xử lý nó qua hai proxy hop trước khi backend echo trả lời.

### 11.2. Đọc log từng hop

~~~bash
sudo tail -f /var/log/nginx/edge-chain.log
sudo tail -f /var/log/nginx/internal-chain.log
sudo tail -f /var/log/nginx/echo-chain.log
~~~

Nếu log hoặc request khác dự kiến, xác nhận bằng **nginx -T** rằng listener và location được nạp đúng. **nginx -T** có thể hiển thị cấu hình nhạy cảm, cần rà soát khi chia sẻ đầu ra.

Để so sánh tình huống **không an toàn**, trong lab riêng có thể thay edge từ **$remote_addr** sang **$proxy_add_x_forwarded_for**, rồi thử request XFF giả một lần nữa. Khi đó backend có thể nhận:

~~~text
1.2.3.4, 127.0.0.1, 127.0.0.1
~~~

Đây là minh họa lý do **phép nối không xác thực nguồn dữ liệu**. Chỉ thử trên hệ thống kiểm soát được; không dùng cấu hình edge nối mù quáng trong một dịch vụ công khai.

### 11.3. Vì sao lab không bật RealIP ở internal?

Nếu internal bật RealIP và thay **$remote_addr** thành địa chỉ từ XFF trước khi tính **$proxy_add_x_forwarded_for**, phép nối có thể sinh địa chỉ trùng lặp theo kiểu phân tích ở mục 7.2. Bài lab cố tình tách việc **nối chuỗi qua các hop** khỏi việc **suy ra IP client theo danh sách tin cậy** để nhìn rõ từng bước.

## 12. Chẩn đoán theo triệu chứng

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Backend luôn thấy IP load balancer | Chưa bật/cấu hình RealIP đúng, hoặc backend chỉ nhìn peer TCP | Kiểm tra chain và peer tin cậy; so **$remote_addr** với XFF. |
| Client có thể tự đổi IP hiển thị trong log | Edge tin XFF client gửi hoặc **set_real_ip_from** quá rộng | Thử request giả XFF ở đường vào công khai; kiểm tra danh sách trusted proxies. |
| XFF chứa lặp IP client | RealIP đã thay **$remote_addr** trước khi **$proxy_add_x_forwarded_for** nối | Ghi **$remote_addr**, **$realip_remote_addr**, **$http_x_forwarded_for** để đối chiếu. |
| Rate limit gộp tất cả người dùng | Khóa rate limit lấy IP của proxy trung gian | Kiểm tra địa chỉ client hữu hiệu trước khi áp dụng giới hạn. |
| Rate limit dễ bị vượt qua bằng XFF giả | RealIP hoặc backend tin giá trị không được xác minh | Thu hẹp trusted proxies; ghi đè tại edge và bảo vệ các hop nội bộ. |
| Ứng dụng coi IP giả là IP thật | Framework lấy phần tử đầu tiên trong XFF | Cấu hình trust proxy đúng và hạn chế kết nối trực tiếp backend. |
| XFF có thêm hop lạ | Có proxy khác trong đường đi hoặc header đầu vào không được chuẩn hóa | Vẽ lại topology, log từng hop, xác nhận nguồn kết nối. |
| **X-Forwarded-Proto** báo http dù client dùng HTTPS | TLS kết thúc ở edge, internal dùng **$scheme** của chặng HTTP | Chuẩn hóa proto tại edge và chỉ tin forwarded proto từ các proxy đã kiểm soát. |
| Không thấy địa chỉ ở **$realip_remote_addr** | Chưa có RealIP rewrite hoặc module/cấu hình không áp dụng | Xem module RealIP, cấu hình trusted proxies và peer thực tế. |
| Nginx không khởi động với RealIP directive | Module chưa được biên dịch/tải hoặc chỉ thị đặt sai ngữ cảnh | Kiểm tra module của bản Nginx và lỗi cụ thể từ **nginx -t**. |
| XFF quá dài hoặc sai định dạng | Nhiều hop, header không được làm sạch hoặc client gửi dữ liệu bất thường | Kiểm tra giới hạn header, log có chọn lọc và chính sách chuẩn hóa đầu vào. |

Đừng mặc định **X-Forwarded-For chính là nguyên nhân của mọi HTTP 502/504**. Đó thường là lỗi kết nối/timeout hoặc upstream. Tuy vậy, cấu hình forwarded headers sai có thể khiến backend từ chối request, tạo redirect nhầm, áp dụng sai ACL hoặc trả lỗi ở tầng ứng dụng.

## 13. Quy trình thiết kế an toàn cho hệ thống nhiều proxy

Với hệ thống Nginx làm cổng chung cho backend HTTP, HTTPS, WebSocket hoặc gRPC, có thể áp dụng quy trình:

1. **Vẽ topology thật**: client, CDN, load balancer, edge Nginx, internal Nginx, backend. Ghi rõ IP/CIDR của peer được quản trị.
2. **Xác định ranh giới đầu tiên được tin cậy**: nơi bắt đầu kiểm soát dữ liệu do client có thể tự cung cấp.
3. **Chuẩn hóa XFF ở edge thích hợp**: ghi đè header không tin cậy hoặc xác minh nó từ CDN/LB đã định danh.
4. **Bảo vệ các hop phía sau**: firewall, ACL, network policy, mTLS hoặc cơ chế xác thực nguồn phù hợp.
5. **Cấu hình RealIP có phạm vi hẹp** khi cần sử dụng địa chỉ client hiệu lực cho log, rate limit, ACL hoặc backend. Không cấp niềm tin bằng một dải CIDR lớn nếu trong đó có workload không được quản trị.
6. **Quy định hợp đồng header**: mỗi hop ghi đè hay nối? Header nào là địa chỉ client tin cậy? Backend được phép nhận request trực tiếp từ đâu?
7. **Thử request giả mạo**: gửi XFF tùy ý ở đường vào công khai và xác nhận nó không thay đổi IP được dùng cho quyền truy cập/rate limit.
8. **Ghi log có chọn lọc**: tách peer thực, địa chỉ client hiệu lực và chuỗi XFF trong giai đoạn điều tra; bảo vệ dữ liệu IP theo chính sách.
9. **Kiểm thử thay đổi topology**: thêm CDN, đổi load balancer, thêm upstream hoặc chuyển container có thể làm thay đổi peer thực tế mà Nginx thấy.

Một chính sách forwarded headers tốt phải thống nhất qua **toàn bộ đường đi**. Chỉ sửa một dòng proxy_set_header ở một server có thể chưa đủ nếu các lớp khác vẫn tin dữ liệu tùy ý.

## 14. Bài tập thực hành và câu hỏi suy luận

### Bài 1. Dự đoán chuỗi

Cho request vào một Nginx chưa bật RealIP:

~~~text
TCP peer:                 10.1.0.5
X-Forwarded-For đầu vào:  198.51.100.24, 10.1.0.3
~~~

Hãy tính **$http_x_forwarded_for**, **$remote_addr** và **$proxy_add_x_forwarded_for**. Nếu đổi **proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;** thành **proxy_set_header X-Forwarded-For $remote_addr;**, backend nhận header gì và thông tin nào bị mất?

### Bài 2. XFF giả tại edge

Client thực là **203.0.113.77** nhưng tự gửi **X-Forwarded-For: 8.8.8.8**. Edge không có trusted proxy phía trước.

1. Nếu edge nối bằng **$proxy_add_x_forwarded_for**, backend nhận chuỗi nào?
2. Nếu edge ghi đè bằng **$remote_addr**, backend nhận chuỗi nào?
3. Vì sao backend không nên lấy phần tử bên trái nhất mà không xác định ai đã gửi nó?

### Bài 3. RealIP qua hai hop

Nginx nhận:

~~~text
TCP peer: 10.20.0.11
XFF: 198.51.100.24, 10.20.0.10
Trusted: 10.20.0.10 và 10.20.0.11
~~~

Hãy xác định **$remote_addr** với **real_ip_recursive off** và **on**. Sau đó dự đoán giá trị **$proxy_add_x_forwarded_for** nếu bật recursive on. Tại sao kết quả có thể chứa IP client lặp lại?

### Bài 4. Ranh giới khi có CDN

Thêm một CDN bên ngoài trước edge Nginx. Edge nhìn thấy peer TCP là IP của CDN, không phải client.

Hãy giải thích vì sao cấu hình **proxy_set_header X-Forwarded-For $remote_addr;** giờ chỉ chuyển IP CDN, cần điều kiện gì trước khi tin header CDN gửi, và vì sao **không** nên dùng **set_real_ip_from 0.0.0.0/0;** để “sửa nhanh”.

### Bài 5. Rate limit và ACL

Một API cần giới hạn **10 request/giây mỗi client** và bảo vệ **/admin/** theo địa chỉ IP. Hãy mô tả những bước xác thực topology cần hoàn thành **trước** khi sử dụng **$binary_remote_addr** làm khóa và áp dụng ACL. Nêu rủi ro khi tất cả người dùng đi qua cùng LB và khi một client có thể tự giả mạo XFF.

### Câu hỏi kiểm tra kiến thức

1. **$proxy_add_x_forwarded_for** có xác thực địa chỉ trong XFF không?
2. Khi không có header XFF đầu vào, biến này thường bằng gì?
3. Vì sao **$remote_addr** có thể khác IP peer TCP sau khi bật RealIP?
4. **$realip_remote_addr** giúp làm rõ điều gì?
5. **real_ip_recursive on** khác **off** thế nào khi có nhiều proxy tin cậy?
6. Tại sao một internal proxy phải chặn request trực tiếp từ nguồn không đáng tin?
7. Khi nào nên ghi đè XFF, khi nào nối thêm, và quyết định dựa trên yếu tố nào?
8. X-Real-IP, X-Forwarded-For và PROXY protocol có cùng cơ chế vận chuyển không?
9. Vì sao không dùng nguyên XFF từ Internet để cấp quyền quản trị?
10. Nếu một log cho thấy **198.51.100.24, 10.20.0.10, 198.51.100.24**, những cấu hình nào cần kiểm tra trước khi kết luận có request loop?

## 15. Kiến thức cần ghi nhớ

- **$proxy_add_x_forwarded_for** tạo chuỗi bằng **XFF đầu vào + $remote_addr**; nếu không có XFF đầu vào, kết quả thường là **$remote_addr**.
- **Phép nối không xác thực địa chỉ**. Header do client gửi có thể giả mạo, nên không tự động tin phần tử đầu tiên hoặc toàn bộ chuỗi.
- **Edge tại ranh giới không đáng tin** thường cần **ghi đè** XFF hoặc chuẩn hóa dựa trên một CDN/LB đã được xác minh; **proxy nội bộ đáng tin** có thể nối tiếp theo hợp đồng đã thống nhất.
- **RealIP** xác định địa chỉ client hiệu lực bằng **set_real_ip_from**, **real_ip_header** và **real_ip_recursive**, nhưng chỉ an toàn khi giới hạn đúng các peer được phép cung cấp header.
- Khi RealIP đã sửa **$remote_addr**, **$proxy_add_x_forwarded_for** có thể nối địa chỉ client đã khôi phục thay vì peer TCP, dẫn tới IP lặp trong chuỗi.
- Quyết định liên quan **rate limit, ACL, logging và bảo mật backend** phải dựa trên ranh giới tin cậy và đường kết nối thực tế, không chỉ trên tên một header HTTP.
- Khi chẩn đoán, đối chiếu **topology → IP peer → XFF nhận được → RealIP → XFF chuyển tiếp → IP backend sử dụng** trước khi sửa cấu hình.
