# Ảnh hưởng của NAT, proxy phía trước và IP gốc đến ip_hash

Một Nginx reverse proxy có hai backend ứng dụng và cấu hình `ip_hash` để cố gắng đưa những request đến từ cùng một địa chỉ client về cùng một backend. Trong môi trường lab, việc này có vẻ ổn định. Nhưng khi triển khai sau CDN, load balancer hoặc NAT của nhà mạng, hàng nghìn người dùng có thể đổ dồn về một node; một người dùng cũng có thể bị chuyển node khi đổi mạng Wi-Fi sang 4G. Vì sao?

Nguyên nhân là **`ip_hash` không biết “người dùng” hay “phiên đăng nhập”; nó chỉ chọn backend dựa trên địa chỉ IP mà Nginx coi là IP client**. Địa chỉ ấy có thể là IP của proxy phía trước, IP công khai do NAT chia sẻ, hoặc IP đã được module realip thay từ header forwarding. Với IPv4, thuật toán `ip_hash` mặc định sử dụng **ba octet đầu** của địa chỉ, nên hai địa chỉ khác nhau trong cùng vùng `/24` cũng có thể chọn cùng một backend.

Bài thuộc chương **Cân bằng tải** của module `NETWORK_PROXY_NGINX`. Module hướng tới cấu hình Nginx làm web server, reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, đồng thời thực hành cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trong bài này, trọng tâm là tác động của **NAT, proxy phía trước, IP gốc và ranh giới tin cậy** đến cơ chế phân phối request của `ip_hash`.

Sau khi học, bạn có thể:

- Giải thích `ip_hash` dùng IP nào và vì sao nó không phải sticky session dựa trên tài khoản.
- Phân tích hệ quả của NAT gia đình, NAT doanh nghiệp, CGNAT, IPv4 cùng `/24`, IPv6 và địa chỉ thay đổi.
- Dự đoán việc phân phối bất thường khi Nginx nhìn thấy IP của CDN hoặc load balancer thay vì IP client.
- Cấu hình `ngx_http_realip_module` để khôi phục IP từ **proxy đáng tin** mà không biến header giả thành quyền điều khiển cân bằng tải.
- So sánh `ip_hash` với round robin, `least_conn` và `hash ... consistent` theo yêu cầu vận hành.
- Quan sát `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for` và `$upstream_addr` để phân biệt “chọn sai backend” với “nhận sai IP”.
- Tái hiện cách hai địa chỉ IPv4 cùng ba octet đầu có xu hướng chung node bằng một lab Nginx có thể kiểm chứng.

## 1. ip_hash giải quyết việc gì?

Nginx có thể khai báo nhóm backend bằng `upstream`:

```nginx
http {
    upstream app_pool {
        ip_hash;

        server 10.0.1.11:9000;
        server 10.0.1.12:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_pool;
            proxy_set_header Host $host;
        }
    }
}
```

`ip_hash` là **phương pháp chọn một backend trong upstream** theo địa chỉ client hiệu lực. Khi tập backend không thay đổi và các điều kiện vận hành bình thường, các request có cùng giá trị đầu vào hash thường đi tới cùng một backend. Đây là một dạng **affinity gần đúng theo địa chỉ mạng**, thường được dùng để hạn chế request của cùng nguồn bị phân tán giữa các node.

```mermaid
flowchart LR
    C1["Client A<br/>IP nguồn A"] --> N["Nginx upstream<br/>ip_hash"]
    C2["Client B<br/>IP nguồn B"] --> N
    N --> B1["Backend 1"]
    N --> B2["Backend 2"]
    N -. "Cùng khóa IP thường<br/>chọn cùng node" .-> B1
```

Những việc `ip_hash` **không** làm:

- Không xác thực danh tính người dùng, session cookie hoặc token.
- Không bảo đảm **một người dùng luôn ở một node** nếu IP của họ đổi.
- Không bảo đảm **hai người dùng khác nhau ở hai node**.
- Không cung cấp failover giữ nguyên session state khi node được chọn bị lỗi.
- Không tự đồng bộ session, cache cục bộ, WebSocket state hay dữ liệu lưu trên ổ đĩa giữa các backend.
- Không tự lấy IP gốc từ `X-Forwarded-For` nếu hệ thống chưa khôi phục IP theo một chuỗi proxy tin cậy.

Mục tiêu cần phân biệt: **cân bằng tải** quyết định đích request, còn **duy trì phiên ứng dụng** quyết định trạng thái nào phải có sẵn để xử lý request ở đích đó.

## 2. Thuật toán ip_hash nhìn IPv4 và IPv6 như thế nào?

Theo cơ chế `ip_hash` của Nginx HTTP upstream:

- Với **IPv4**, giá trị hash dựa trên **ba octet đầu** của địa chỉ client.
- Với **IPv6**, thuật toán xét **toàn bộ địa chỉ**.
- Một địa chỉ/khóa nhất định có xu hướng được gán vào cùng server khi danh sách và trạng thái upstream giữ nguyên.

### 2.1. IPv4: địa chỉ khác nhau trong cùng /24 có cùng phần đầu

Ví dụ:

| IPv4 của client mà Nginx dùng | Ba octet đầu | Khóa địa chỉ đối với ip_hash | Hệ quả |
| --- | --- | --- | --- |
| `198.51.100.10` | `198.51.100` | Cùng nhóm A | Cùng lựa chọn backend với các dòng cùng nhóm A trong điều kiện tương đương |
| `198.51.100.240` | `198.51.100` | Cùng nhóm A | Dù host khác, thuật toán nhìn cùng phần IPv4 |
| `198.51.101.10` | `198.51.101` | Nhóm B | Có thể chọn backend khác, nhưng **không bắt buộc** |
| `203.0.113.42` | `203.0.113` | Nhóm C | Có thể trùng node với A hoặc B vì số backend hữu hạn |
| `203.0.113.99` | `203.0.113` | Cùng nhóm C | Cùng khóa với `203.0.113.42` |

Các dải `198.51.100.0/24` và `203.0.113.0/24` dùng để **minh họa**, không phải IP máy chủ thật.

Điểm quan trọng: **ba octet đầu giống nhau → cùng giá trị đầu vào hash theo địa chỉ**, nhưng **ba octet đầu khác nhau không bảo đảm chọn server khác**. Hai khóa khác nhau có thể cùng ánh xạ vào một node vì chỉ có vài backend để lựa chọn.

Đừng nhầm quy tắc này với subnet mask cấu hình của giao diện mạng: Nginx không hỏi mạng client có thực sự dùng netmask `/24` hay không. Đây là cách `ip_hash` xử lý dữ liệu địa chỉ IPv4.

### 2.2. IPv6: toàn bộ địa chỉ tham gia

Với IPv6, Nginx không dùng quy tắc “ba octet đầu” như IPv4. Điều đó có nghĩa:

- Hai địa chỉ IPv6 cùng một prefix mạng có thể cho khóa hash khác nhau.
- Một thiết bị dùng IPv6 privacy address hoặc đổi địa chỉ theo thời gian có thể chuyển backend.
- IPv6 không bảo đảm “mỗi người dùng là một IP”; proxy, gateway và cách triển khai mạng vẫn có thể thay đổi IP mà Nginx quan sát.
- Nếu một người dùng đi lúc bằng IPv4, lúc bằng IPv6, đầu vào hash khác nhau; kết quả sticky không được bảo đảm.

**Không xây dựng tính đúng đắn của session ứng dụng dựa trên giả định địa chỉ IPv4/IPv6 là định danh người dùng ổn định.**

### 2.3. ip_hash không đồng nghĩa cân bằng đều

Với bốn backend có công suất tương đương, `ip_hash` **không hứa** mỗi backend nhận đúng 25% request. Lưu lượng lệch mạnh khi:

- Phần lớn request đến từ một vài IP hoặc vài vùng IPv4 `/24`.
- Một NAT tập trung hàng nghìn client đằng sau một IP public.
- Một reverse proxy phía trước che toàn bộ IP gốc.
- Một vài người dùng phát request nhiều hơn phần lớn người dùng còn lại.
- Backend có trọng số, tình trạng lỗi hoặc khả năng tiếp nhận khác nhau.

Một số phương pháp cân bằng theo thời điểm như round robin hoặc `least_conn` sẽ có tính chất khác; chúng không tự giải quyết yêu cầu sticky theo phiên. Việc chọn thuật toán cần dựa trên **phân phối traffic thực tế**, không chỉ số backend.

## 3. NAT gia đình, văn phòng và CGNAT tác động ra sao?

**NAT (Network Address Translation)** có thể cho nhiều thiết bị private IP chia sẻ cùng một địa chỉ IP công khai. Ví dụ:

```text
Laptop A 192.168.1.10 ─┐
Điện thoại B .11      ─┼─> Router NAT ──> 203.0.113.9 ──> Nginx
Máy C .12             ─┘
```

Nginx trên Internet thấy kết nối từ `203.0.113.9` (nếu không có proxy khác phía trước), không thấy các địa chỉ private `192.168.1.x` ở mạng gia đình. Do đó, các thiết bị thường tạo cùng khóa hash dù là **những người dùng khác nhau**.

```mermaid
flowchart LR
    A["Client A<br/>192.168.1.10"] --> G["Router NAT<br/>203.0.113.9"]
    B["Client B<br/>192.168.1.11"] --> G
    C["Client C<br/>192.168.1.12"] --> G
    G -->|"Cùng IP public"| N["Nginx ip_hash"]
    N --> S1["Backend được gán"]
    N -. "Có thể gây lệch tải" .-> S2["Backend khác"]
```

### 3.1. Một NAT lớn có thể “dồn tải” về một backend

Giả sử một công ty có 2.000 nhân viên cùng truy cập ứng dụng qua gateway NAT với một IP public. Nếu backend ứng dụng được chọn theo `ip_hash`, **đa số request của họ có thể tập trung vào cùng một node**. Thêm bốn backend không nhất thiết chia đều nhóm người dùng này.

Đây là một tình huống **hotspot**: máy được chọn có CPU, bộ nhớ, kết nối hoặc session lớn hơn các máy còn lại. Những node khác có thể còn nhiều tài nguyên rảnh.

Không nên coi hiện tượng này là “Nginx round robin bị hỏng”. `ip_hash` đang vận hành theo khóa nó được giao, nhưng **khóa IP không phản ánh tốt số lượng người dùng hoặc khối lượng công việc**.

### 3.2. CGNAT: nhiều thuê bao có thể chung IPv4

Với **Carrier-Grade NAT (CGNAT)**, nhà mạng có thể cho nhiều thuê bao chia sẻ một hoặc một nhóm IPv4 công khai. Nginx thường không thể tách từng người dùng chỉ từ IPv4 nguồn. Các thuê bao ở nhiều mạng truy cập có thể trùng IP public hoặc nằm trong những IPv4 cùng ba octet đầu.

Hệ quả:

- Nhiều người dùng không liên quan bị gán vào cùng backend.
- Biểu đồ request per node có thể lệch theo giờ và mạng di động.
- Thay đổi gateway NAT của nhà mạng có thể làm người dùng đổi khóa hash.
- Session state chỉ lưu trong RAM backend dễ bị gián đoạn nếu người dùng đổi đường ra Internet.
- IP không đủ tin cậy để nhận dạng, chống gian lận hoặc phân quyền; đó là vấn đề khác với cân bằng tải.

### 3.3. Hai thiết bị dùng hai IPv4 public vẫn có thể dính nhau

Do `ip_hash` dùng ba octet đầu IPv4, `198.51.100.7` và `198.51.100.210` có cùng đầu vào hash, **ngay cả khi chúng không cùng NAT**.

Tương tự, một tổ chức dùng các IPv4 public liên tiếp trong cùng `/24` có thể có nhiều client khác nhau nhưng vẫn tập trung về cùng node. Lượng lưu lượng quan trọng là số **khóa IPv4 ba-octet độc lập**, không chỉ số địa chỉ nguồn đầy đủ.

### 3.4. Đổi mạng có thể làm “mất stickiness”

Một người dùng đang trên Wi-Fi có IP public `198.51.100.7`, rồi chuyển sang 4G có IP `203.0.113.42`. Nếu hai khóa này ánh xạ tới hai backend khác nhau, request tiếp theo có thể đến backend mới.

Nếu ứng dụng lưu session đăng nhập **chỉ trong RAM của backend cũ**, người dùng có thể phải đăng nhập lại. Cách sửa bền vững là tách session state hoặc thiết kế cơ chế sticky theo phiên phù hợp, **không phải cố gắng biến IP thành danh tính bất biến**.

## 4. Proxy phía trước: IP mà Nginx nhìn thấy có thể là của CDN/LB

Một vấn đề khác thường gặp hơn cả NAT là Nginx không nhận TCP từ client mà từ **proxy phía trước**:

```mermaid
flowchart LR
    C1["Client A"] --> E["CDN / Edge LB<br/>10.0.0.10"]
    C2["Client B"] --> E
    C3["Client C"] --> E
    E -->|"TCP peer = 10.0.0.10"| N["Origin Nginx<br/>ip_hash"]
    N --> B1["App node 1"]
    N --> B2["App node 2"]
```

Nếu không có realip hay cơ chế truyền địa chỉ đáng tin tương đương, `$remote_addr` tại Nginx origin thường là **IP của edge**, ví dụ `10.0.0.10`.

Điều đó có nghĩa:

- A, B, C đều có **cùng khóa IP** tại origin.
- Toàn bộ lưu lượng từ một IP edge có thể đi cùng một backend.
- Thêm client hoặc tăng số worker **không tự làm khóa khác nhau**.
- Nếu CDN dùng nhiều địa chỉ egress, origin có thể nhìn thấy một vài IP CDN thay cho hàng triệu IP người dùng.
- Khi CDN/LB thay IP egress, mapping backend có thể đổi dù người dùng không đổi mạng.

Đây là lỗi quan sát phổ biến: “đã bật `ip_hash`, nhưng mọi request đều vào node 2”. Trước khi thay thuật toán, phải hỏi **Nginx thực sự đang hash địa chỉ nào**.

### 4.1. Host, SNI và địa chỉ client là ba khái niệm khác nhau

Một request HTTPS có thể có:

- TLS SNI là `app.example.test`.
- HTTP `Host` hoặc `:authority` là `app.example.test`.
- TCP peer của origin là `10.0.0.10`, tức edge.
- `X-Forwarded-For` ghi địa chỉ mà edge tuyên bố là client.

**`ip_hash` không băm `Host` hay SNI.** Nó dùng địa chỉ client hiệu lực của request. Đừng nhầm vấn đề chọn virtual host với vấn đề chọn node trong `upstream`.

### 4.2. Ngay cả khi edge có XFF, ip_hash chưa chắc đã dùng nó

Proxy phía trước có thể gửi:

```http
X-Forwarded-For: 203.0.113.24
X-Real-IP: 203.0.113.24
X-Forwarded-Proto: https
```

Nginx origin không mặc nhiên thay IP client hiệu lực từ những giá trị này. Nếu không cấu hình realip phù hợp, `ip_hash` vẫn có thể dựa trên IP peer edge `10.0.0.10`.

**Header tồn tại trong log không chứng minh nó đã ảnh hưởng đến thuật toán upstream.** Cần đối chiếu `$remote_addr` sau realip và backend thực nhận.

## 5. X-Forwarded-For dễ bị giả: không được sửa bằng cách tin mọi IP

Một client có thể tự gửi:

```http
GET /api/orders HTTP/1.1
Host: app.example.test
X-Forwarded-For: 192.0.2.77
```

Nếu edge dùng:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

thì edge thường **giữ phần đầu** XFF do client đưa vào, rồi nối thêm IP peer mà edge quan sát:

```http
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

Với ví dụ này:

| Giá trị | Nguồn | Có thể tin trực tiếp? |
| --- | --- | --- |
| `192.0.2.77` | Client tự khai | Không |
| `203.0.113.24` | Edge đã kết nối tới client và thêm IP peer vào XFF | Có thể tin theo chính sách edge, nếu edge thực sự là ingress được bảo vệ |
| `10.0.0.10` | IP peer origin nhìn thấy của edge | Là thông tin kết nối, nhưng không phải IP người dùng |

Nếu backend hoặc Nginx lấy **phần tử đầu tiên** của XFF mà không xét trust chain, kẻ gửi có thể ảnh hưởng đến việc chọn backend, rate limit hoặc ACL.

**Tuyệt đối không** cấu hình:

```nginx
# Không dùng trên listener public:
# set_real_ip_from 0.0.0.0/0;
# real_ip_header X-Forwarded-For;
```

Với cách tin mọi địa chỉ là proxy, client có thể tự đặt XFF và làm Nginx thay đổi IP client hiệu lực. Khi đó `ip_hash` có nguy cơ trở thành thuật toán **do client điều khiển qua header giả**, đồng thời các chính sách theo `$remote_addr` cũng có thể bị ảnh hưởng.

## 6. Khôi phục IP gốc bằng ngx_http_realip_module

Nginx cung cấp **`ngx_http_realip_module`** để thay địa chỉ client hiệu lực dựa trên thông tin do **proxy đáng tin** chuyển tới.

Giả sử topology:

```text
Client 203.0.113.24
       |
       v
Edge Nginx: 10.0.0.10
       |  TCP tới origin từ 10.0.0.10
       |  X-Forwarded-For: 203.0.113.24
       v
Origin Nginx: 10.0.0.20:8080
       |
       v
Upstream: app1 / app2
```

Tại **origin**, khi chỉ cho phép edge `10.0.0.10` truy cập:

```nginx
# Đặt trong http {} của origin hoặc context phù hợp.
set_real_ip_from 10.0.0.10/32;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

upstream app_pool {
    ip_hash;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Khi request có peer thuộc tập trusted proxy và XFF hợp lệ, realip có thể đặt `$remote_addr` thành `203.0.113.24`. Sau đó, `ip_hash` sử dụng **địa chỉ hiệu lực này** để lựa chọn node thay vì IP của edge.

### 6.1. Ý nghĩa của từng directive

| Directive / biến | Vai trò | Hệ quả khi cấu hình sai |
| --- | --- | --- |
| `set_real_ip_from 10.0.0.10/32;` | Chỉ tin peer có địa chỉ `10.0.0.10` khi nhận thông tin IP | Chọn quá rộng cho phép nguồn khác giả XFF; quá hẹp không khôi phục IP |
| `real_ip_header X-Forwarded-For;` | Chỉ ra header chứa chuỗi địa chỉ để realip phân tích | Chọn nhầm header, IP hiệu lực không đúng |
| `real_ip_recursive on;` | Khi có peer tin cậy, xét chuỗi từ phía phải để chọn địa chỉ không thuộc dải tin cậy cuối cùng | Nếu topology có nhiều hop, bật/tắt sai có thể chọn IP proxy khác |
| `$remote_addr` | Địa chỉ client hiệu lực; có thể đã được realip thay | Dùng cho `ip_hash` và nhiều policy theo IP |
| `$realip_remote_addr` | Địa chỉ peer ban đầu trước khi bị realip thay, khi module có dữ liệu | Giúp xác nhận request thật sự đến từ edge |
| `$http_x_forwarded_for` | Chuỗi XFF raw Nginx nhận được | Có thể chứa dữ liệu tự khai, không tự là IP tin cậy |

**Điều kiện bắt buộc:** Nginx origin phải bị giới hạn đường kết nối từ proxy tin cậy (qua network policy, firewall, listener private hoặc cơ chế tương đương). `set_real_ip_from` bảo vệ logic realip theo peer, **không thay thế** việc chống bypass edge, xác thực ứng dụng hay bảo vệ mạng.

### 6.2. Vì sao dùng real_ip_recursive on?

Ví dụ origin nhận:

```text
TCP peer: 10.0.0.10 (edge)
X-Forwarded-For: 192.0.2.77, 203.0.113.24
```

Giả sử:

- `192.0.2.77` là giá trị client tự khai.
- `203.0.113.24` là IP thật edge thấy ở kết nối client.
- Origin chỉ tin `10.0.0.10`.

Nếu `real_ip_recursive on`, Nginx tìm địa chỉ **không tin cậy cuối cùng** theo chuỗi và có thể chọn `203.0.113.24`, thay vì tùy tiện dùng phần tử đầu tiên `192.0.2.77`.

Nếu có CDN trước edge, cần thêm các hop tin cậy **đúng địa chỉ thực và đúng vai trò**. Không có quy tắc “cứ lấy IP thứ hai trong XFF là đúng” áp dụng cho mọi mạng. Thuật toán chỉ có ý nghĩa khi mỗi proxy trong chuỗi **thực sự thêm/chuẩn hóa IP peer mà nó quan sát**.

### 6.3. Cách đơn giản ở edge đầu tiên: viết lại XFF bằng IP quan sát

Nếu edge Nginx là ingress HTTP đầu tiên, trực tiếp kết nối với client và không có CDN trước nó:

```nginx
# Trong location proxy của EDGE đầu tiên.
proxy_set_header Host app.example.test;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto https;
```

Ở đây, edge **không giữ phần XFF client tự gửi**. Origin có thể đọc XFF từ một nguồn đã được xác thực theo đường kết nối. Nếu edge lại đứng sau CDN, `$remote_addr` thường là IP CDN; phải xử lý trust chain của CDN **tại edge** trước khi gán XFF như trên.

### 6.4. Một số lỗi trust phổ biến

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Tin `0.0.0.0/0` | Client trực tiếp có thể giả IP, tác động `ip_hash`, ACL và log | Chỉ tin CIDR cụ thể của proxy trực tiếp |
| Tin mọi `10.0.0.0/8` trong mạng nhiều ứng dụng | Pod/service khác có thể tự gửi XFF giả | Thu hẹp danh sách trusted peer và bảo vệ mạng |
| Edge dùng `$proxy_add_x_forwarded_for`, app lấy phần tử đầu | Giữ lại IP giả từ client | Chuẩn hóa tại ingress; app hiểu trust chain |
| Origin nghe public và cho bypass edge | Client bỏ qua WAF, auth và chuẩn hóa header | Giới hạn mạng, bảo vệ đường tới origin |
| Đọc IP từ `$http_x_forwarded_for` để tự chọn shard | Lấy raw header làm quyết định cân bằng tải | Dùng IP hiệu lực từ realip đáng tin hoặc khóa phiên |
| Realip có nhưng log chỉ ghi `$remote_addr` | Khó phân biệt peer edge với IP đã thay | Ghi thêm `$realip_remote_addr` và XFF raw ở môi trường kiểm tra |

## 7. NAT và realip là hai vấn đề khác nhau

Một câu hỏi quan trọng: **bật realip có giải quyết được NAT không?**

**Không.** Realip giúp lấy lại **địa chỉ mà proxy phía trước đã quan sát**, chứ không đảo ngược NAT để tìm địa chỉ private hoặc người dùng thực ở sau NAT.

Ví dụ:

```text
Thiết bị A 192.168.1.10 ─┐
Thiết bị B 192.168.1.11 ─┼─> NAT public 203.0.113.9
Thiết bị C 192.168.1.12 ─┘                  |
                                           v
                                    Edge / CDN
                                           |
                             XFF: 203.0.113.9
                                           |
                                           v
                                   Origin ip_hash
```

Dù realip cấu hình hoàn hảo, origin chỉ khôi phục `203.0.113.9` — cùng IP public cho A, B và C. Ba người dùng vẫn chia sẻ khóa `ip_hash`.

Bảng phân biệt:

| Tình huống | IP Nginx origin thấy trước realip | IP có thể khôi phục sau realip đúng | Còn giới hạn nào? |
| --- | --- | --- | --- |
| Client trực tiếp, không NAT, không proxy | IP public của client | Không cần thay | IPv4 cùng `/24` vẫn cùng khóa |
| Một NAT gia đình, không proxy | IP public của router NAT | Không có IP cá nhân từng thiết bị | Nhiều người cùng khóa |
| Client → edge → origin | IP edge | IP client mà edge quan sát | Nếu client sau NAT, đó vẫn là IP NAT |
| Client → CDN → edge → origin | IP edge | IP client do chuỗi tin cậy khôi phục | Cần xác thực CDN và không bị bypass |
| IPv6 privacy address | IPv6 client/proxy hiệu lực | Có thể là địa chỉ IPv6 hiện tại | Địa chỉ đổi theo thời gian gây mất affinity |

**Khôi phục IP chính xác** là điều cần để `ip_hash` hoạt động theo nguồn mong muốn, nhưng **không biến IP thành một khóa phiên tốt cho mọi mạng**.

## 8. Khi backend thay đổi: ip_hash không bảo đảm sticky tuyệt đối

Ngay cả khi IP được xác định đúng và ổn định, lựa chọn backend vẫn có thể thay đổi trong một số tình huống:

- **Backend được thêm/bớt:** mapping giữa các khóa hash và danh sách node có thể đổi.
- **Node down hoặc bị đánh dấu không khả dụng:** Nginx cần chuyển sang node khác để phục vụ request, tùy cơ chế retry/failover.
- **Trọng số node thay đổi:** phân phối có thể đổi theo cấu hình.
- **Lỗi kết nối upstream:** request có thể được thử trên server khác theo `proxy_next_upstream` và các điều kiện liên quan, không phải mọi request đều được replay an toàn.
- **IP nguồn của client đổi:** khóa hash đổi dù topology backend giữ nguyên.
- **Proxy egress thay đổi hoặc realip bị cấu hình khác giữa các instance:** các request qua instance khác có thể nhìn thấy IP hiệu lực khác nhau.

### 8.1. Giữ vị trí node bằng down khi tạm bảo trì

Theo hướng dẫn Nginx cho `ip_hash`, khi một server cần tạm thời loại khỏi nhóm, có thể dùng tham số `down` để giữ vị trí trong tập backend:

```nginx
upstream app_pool {
    ip_hash;

    server 10.0.1.11:9000;
    server 10.0.1.12:9000 down; # Tạm loại node nhưng giữ slot trong cấu hình.
    server 10.0.1.13:9000;
}
```

Điều này giúp tránh những thay đổi mapping không cần thiết do **xóa hẳn dòng server**. Tuy nhiên, request vốn sẽ tới node down vẫn phải được xử lý bởi node còn hoạt động theo thuật toán/failover. **Không** thể giữ nguyên session RAM trên node đã ngừng bằng cách đặt `down`.

### 8.2. ip_hash và failover không giống HA của session

Giả sử user A có session ở node 1. Node 1 lỗi; Nginx chuyển request sang node 2. Nếu node 2 không có session, app có thể trả 401 dù reverse proxy vẫn trả kết nối thành công.

Mô hình bền vững hơn:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx LB"]
    N --> A["App A"]
    N --> B["App B"]
    A --> S[("Kho session / dữ liệu chung")]
    B --> S
```

Khi session được lưu trong kho chung hoặc mã hóa/xác minh độc lập tại mỗi node, việc chọn backend khác không làm mất toàn bộ trạng thái đăng nhập. Cần thiết kế tính nhất quán, thời hạn session và độ sẵn sàng của kho dữ liệu phù hợp.

**Stickiness là tối ưu hành vi định tuyến, không thay thế kiến trúc ứng dụng có khả năng failover.**

## 9. Các thuật toán khác và khi nào nên cân nhắc

Trong upstream HTTP Nginx có các chiến lược:

| Phương pháp | Khóa/quy tắc chọn | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Mặc định (weighted round robin) | Chia request theo vòng và trọng số | Dễ hiểu, thường phân phối ổn với request tương đương | Không bám theo client/session |
| `least_conn;` | Ưu tiên server có ít kết nối hoạt động hơn, tính đến trọng số | Hữu ích khi thời gian request rất khác nhau | Không sticky; kết nối không đồng nghĩa CPU/load |
| `ip_hash;` | IP hiệu lực; IPv4 ba octet đầu, IPv6 toàn bộ | Đơn giản cho affinity theo nguồn mạng | NAT/CGNAT/CDN làm tập trung; IP đổi làm mất affinity |
| `hash $some_key consistent;` | Hash một giá trị được chọn, thuật toán consistent hash | Có thể định tuyến theo khóa ứng dụng ổn định và giảm mức thay đổi mapping khi topology đổi | Chất lượng khóa quan trọng; không tự đảm bảo auth, uniform distribution hay session HA |
| Sticky theo cookie/session do hệ thống hỗ trợ | Cookie hoặc token định tuyến được kiểm soát | Gần với nhận dạng phiên hơn IP | Cần cơ chế sticky phù hợp, bảo vệ cookie, xử lý failover |

Ví dụ chuyển sang khóa ổn định khác khi kiến trúc cho phép:

```nginx
# Minh họa ý tưởng, KHÔNG dùng cookie không tin cậy
# như một bằng chứng về quyền truy cập.
upstream app_pool_by_route {
    hash $cookie_route_key consistent;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    server 10.0.1.13:9000;
}
```

Cần có cơ chế phát và xác thực `route_key` phù hợp; giá trị rỗng hoặc giá trị client tự sửa có thể làm dồn tải hoặc tạo mapping tùy ý. **Hash theo cookie không xác thực không phải session bảo mật**. Một số cơ chế sticky session tích hợp khác có thể phụ thuộc phiên bản hoặc sản phẩm Nginx; kiểm tra hỗ trợ thật trước khi dựa vào một directive không có trong build đang dùng.

### 9.1. Nếu dùng sticky để giữ dữ liệu trong RAM, đang giải quyết vấn đề gì?

Đặt các câu hỏi:

1. Session có thật sự cần nằm trên một node, hay có thể lưu trong kho chung?
2. Nếu node hỏng, user có thể tiếp tục mà không mất dữ liệu không?
3. Nếu user đổi mạng hoặc IPv6 address, điều gì xảy ra?
4. Có nhiều user sau NAT cần chia tải đều không?
5. Trường hợp WebSocket/kết nối dài có hành vi khác HTTP request ngắn ra sao?
6. Cách đo độ lệch backend có thể phân biệt hot user với hot IP không?

Với đa số API stateless, thường không cần ép affinity theo IP; cân bằng request và dữ liệu chia sẻ có thể đơn giản, bền vững hơn. Với ứng dụng legacy giữ session cục bộ, sticky có thể là biện pháp chuyển tiếp, nhưng vẫn cần chiến lược failover.

## 10. Demo Nginx: cùng IP peer, XFF khác nhau nhưng ip_hash không đổi

Lab sau chạy trên **một Nginx thử nghiệm** dùng bốn listener loopback:

- `127.0.0.1:9001` và `127.0.0.1:9002` là hai backend giả lập, mỗi backend trả tên node.
- `127.0.0.1:8081` là reverse proxy **không bật realip**.
- `127.0.0.1:8082` là reverse proxy **bật realip nhưng chỉ tin loopback** để mô phỏng một edge trusted hop trong môi trường lab.

**Cảnh báo an toàn:** phép thử trên `8082` được cố tình thiết kế để **client local loopback đóng vai proxy đáng tin** và gửi header XFF tùy ý. Đây là công cụ mô phỏng, **không được mở port đó ra Internet**, không thay `set_real_ip_from 127.0.0.1/32` thành `0.0.0.0/0` và không sao chép cơ chế tin header lab vào production.

### 10.1. Cấu hình lab

Đặt vào **context `http`** của một instance lab và bảo đảm các port trống:

```nginx
upstream demo_nodes {
    ip_hash;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

# Backend A
server {
    listen 127.0.0.1:9001;
    server_name demo-backend-a;

    location / {
        default_type text/plain;
        return 200 "node=A\nobserved_ip=$http_x_observed_ip\nxff=$http_x_forwarded_for\n";
    }
}

# Backend B
server {
    listen 127.0.0.1:9002;
    server_name demo-backend-b;

    location / {
        default_type text/plain;
        return 200 "node=B\nobserved_ip=$http_x_observed_ip\nxff=$http_x_forwarded_for\n";
    }
}

# Không realip: ip_hash dựa trên peer loopback.
server {
    listen 127.0.0.1:8081;
    server_name direct-lab;

    location / {
        proxy_pass http://demo_nodes;
        proxy_set_header Host demo-backend;
        proxy_set_header X-Observed-IP $remote_addr;
        proxy_set_header X-Forwarded-For $http_x_forwarded_for;
    }
}

# Mô phỏng origin tin MỘT proxy peer là 127.0.0.1.
server {
    listen 127.0.0.1:8082;
    server_name trusted-lab;

    set_real_ip_from 127.0.0.1/32;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    location / {
        proxy_pass http://demo_nodes;
        proxy_set_header Host demo-backend;
        proxy_set_header X-Observed-IP $remote_addr;
        proxy_set_header X-Forwarded-For $http_x_forwarded_for;
    }
}
```

Trong hai backend giả lập, `$http_x_observed_ip` là header mà proxy trước đã đặt. Nó là một marker quan sát **cho lab**, không phải cơ chế xác thực IP của app. Vì backend thật không nên chỉ tin một header tùy ý từ nguồn không đáng tin, các listener backend đều bind **loopback**.

### 10.2. Bước 1: cùng peer và XFF bị thay đổi nhưng không realip

Đảm bảo Nginx đã nạp cấu hình lab:

```bash
sudo nginx -t
sudo nginx -s reload
```

Sau đó thử với port 8081:

```bash
curl -sS -H 'X-Forwarded-For: 198.51.100.7' \
  http://127.0.0.1:8081/

curl -sS -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8081/
```

Kết quả **không nên được đoán node cụ thể là A hay B**. Điều cần quan sát:

- Cả hai request đi từ peer loopback `127.0.0.1` tới listener 8081.
- Header `xff` trong body có thể thay đổi theo request.
- `observed_ip` vẫn là `127.0.0.1` khi không có realip.
- Khi nhóm upstream và trạng thái các node ổn định, cả hai request dùng cùng khóa `ip_hash` và thường chọn **cùng một node**.

Đây là chứng minh rằng chỉ thay đổi **header XFF thô** không đủ để thay đầu vào `ip_hash` của Nginx khi chưa cấu hình IP client hiệu lực.

### 10.3. Bước 2: mô phỏng một trusted edge trong lab

Thử port 8082, nơi listener cố tình chỉ tin peer loopback và dùng XFF để thay IP hiệu lực:

```bash
# Cùng /24, khác octet cuối
curl -sS -H 'X-Forwarded-For: 198.51.100.7' \
  http://127.0.0.1:8082/

curl -sS -H 'X-Forwarded-For: 198.51.100.210' \
  http://127.0.0.1:8082/

# Khác /24
curl -sS -H 'X-Forwarded-For: 198.51.101.7' \
  http://127.0.0.1:8082/

curl -sS -H 'X-Forwarded-For: 203.0.113.42' \
  http://127.0.0.1:8082/
```

Kỳ vọng cần kiểm tra:

| IP được khai trong lab | `observed_ip` kỳ vọng | Phần đầu cho IPv4 ip_hash | So sánh lựa chọn |
| --- | --- | --- | --- |
| `198.51.100.7` | `198.51.100.7` | `198.51.100` | Nhóm X |
| `198.51.100.210` | `198.51.100.210` | `198.51.100` | **Cùng node** với dòng trên khi upstream ổn định |
| `198.51.101.7` | `198.51.101.7` | `198.51.101` | Có thể khác hoặc trùng node với nhóm X |
| `203.0.113.42` | `203.0.113.42` | `203.0.113` | Có thể khác hoặc trùng node với các nhóm kia |

Với chỉ hai backend, hai khóa khác nhau **không bắt buộc** phân bố vào hai node khác nhau. Nếu tất cả test rơi vào A, điều đó chưa tự chứng minh `ip_hash` không chạy; cần quan sát `observed_ip`, cấu hình realip và thử nhiều khóa khác, đồng thời theo dõi trạng thái backend.

**Điều quan trọng nhất của lab:** khi realip được phép áp dụng cho trusted peer, đầu vào `ip_hash` có thể thay đổi theo IP hiệu lực. Việc mô phỏng này **không** có nghĩa client Internet nên được phép tự khai IP của mình.

### 10.4. Bước 3: thử giới hạn tin cậy bằng cách xem peer

Trong lab ở cùng máy, `127.0.0.1` được giả định là edge, nên việc chấp nhận XFF từ local process là **cố ý**. Production thường không thể dựa vào cùng giả định nếu mọi service/pod trên node đều có thể gọi origin loopback.

Khi triển khai thật, cần thử bằng **đường vào không tin cậy** để chứng minh header giả không làm đổi `$remote_addr` hiệu lực. Không công bố công khai một listener chấp nhận XFF từ mọi client, kể cả trong thời gian kiểm thử.

## 11. Log để xác định Nginx đang hash IP nào

Đoán từ body backend là không đủ khi nhiều node có hostname giống nhau. Cần log tại **Nginx origin** trước khi quyết định thuật toán có vấn đề.

Ví dụ trong `http`:

```nginx
log_format iphash_trace
    'request="$request" '
    'effective_ip="$remote_addr" original_peer="$realip_remote_addr" '
    'xff="$http_x_forwarded_for" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'status=$status request_time=$request_time';

access_log /var/log/nginx/iphash-trace.log iphash_trace;
```

| Trường | Cần hỏi gì? |
| --- | --- |
| `effective_ip=$remote_addr` | Nginx hiện coi IP client là gì — IP edge, NAT hay IP đã realip? |
| `original_peer=$realip_remote_addr` | Peer thực trước khi realip thay là ai? Trường có ý nghĩa khi realip đã thay IP |
| `xff=$http_x_forwarded_for` | Header raw chứa những giá trị nào? Có phần client có thể tự khai không? |
| `upstream=$upstream_addr` | Nginx đã kết nối đến node nào? Có thử nhiều node không? |
| `upstream_status=$upstream_status` | Mỗi lần upstream phản hồi thế nào? |
| `status=$status` | Status cuối tới client là gì? Không dùng nó thay thế upstream selection |
| `request_time` | Request có bị chậm khi node hot hay không? |

Ví dụ log **minh họa**, không phải kết quả đã chạy:

```text
effective_ip="10.0.0.10" original_peer="-" xff="203.0.113.24" upstream="10.0.1.11:9000" upstream_status="200" status=200
effective_ip="10.0.0.10" original_peer="-" xff="198.51.100.7" upstream="10.0.1.11:9000" upstream_status="200" status=200
```

Ở hai dòng này, `$remote_addr` đều là edge dù XFF khác nhau — dấu hiệu origin chưa khôi phục IP hiệu lực theo ý định.

Sau cấu hình realip hợp lệ, log có thể thành:

```text
effective_ip="203.0.113.24" original_peer="10.0.0.10" xff="203.0.113.24" upstream="10.0.1.11:9000" upstream_status="200" status=200
effective_ip="198.51.100.7" original_peer="10.0.0.10" xff="198.51.100.7" upstream="10.0.1.12:9000" upstream_status="200" status=200
```

Địa chỉ upstream trong hai dòng sau chỉ **minh họa** các kết quả có thể xảy ra; không hứa hai khóa IP này chắc chắn được chọn vào hai node khác nhau.

### 11.1. Quan sát proxy IP sai khác với thuật toán phân phối sai

Nếu `$remote_addr` của mọi request đều là `10.0.0.10`, vấn đề chủ yếu là **nguồn IP hiệu lực**. Nếu `$remote_addr` đã đa dạng đúng như kỳ vọng nhưng traffic vẫn lệch, cần xét **NAT/CGNAT**, ba octet đầu IPv4, phân bố request theo người dùng, trọng số và node có lỗi.

Nếu `$upstream_addr` ghi nhiều địa chỉ hoặc `$upstream_status` có nhiều mã, có thể request đã đi qua cơ chế retry/failover. Không quy toàn bộ hiện tượng về một kết quả hash ban đầu.

## 12. Mối quan hệ với rate limiting, ACL và bảo mật

Realip thường được dùng cùng `ip_hash` nhưng cũng ảnh hưởng đến nhiều quyết định khác.

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Khi realip được cấu hình đúng, `$binary_remote_addr` phản ánh IP client hiệu lực và có thể hỗ trợ rate limit theo nguồn quan sát. Khi realip sai:

- **Tất cả client chung IP edge:** vô tình bị limit cùng nhau.
- **Tin XFF giả:** kẻ gửi có thể đổi IP tự khai để tránh bucket limiter.
- **NAT/CGNAT:** nhiều người thật vẫn có thể cùng bucket dù IP đã được khôi phục đúng.
- **ACL `allow`/`deny`:** nếu IP hiệu lực bị thay sai, request ngoài có thể được xem là IP nội bộ/được phép.

Vì vậy không được coi realip chỉ là một chi tiết để “làm `ip_hash` công bằng hơn”. Đó là một **quyết định ranh giới tin cậy** ảnh hưởng đến routing, bảo mật và audit.

### 12.1. Không dùng X-Forwarded-For để xác thực người dùng

Một client có thể tự đặt `X-Forwarded-For: 127.0.0.1` hoặc địa chỉ “được cho phép”. Nếu backend cho phép truy cập `/admin` dựa trên một giá trị XFF không xác thực, kẻ đó có thể vượt qua kiểm soát IP.

Danh tính và quyền truy cập cần được xác thực bởi ứng dụng/cơ chế tin cậy, không dùng `ip_hash` hoặc header IP như **bằng chứng đăng nhập**. Với API có người dùng xác thực, session/cookie/token và authorization policy phải được kiểm tra độc lập với backend được chọn.

### 12.2. Kế thừa proxy_set_header có thể làm hỏng chuỗi IP

Ví dụ:

```nginx
http {
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header Host app.example.test;

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Do `location /api/` có `proxy_set_header` riêng, tập `proxy_set_header` ở `http` **không tự được kế thừa như từng header độc lập**. Một cấu hình chỉ thêm request ID có thể làm upstream mất quy tắc ghi đè Host/XFF mà bạn tưởng vẫn còn.

Để chuyển tiếp IP đáng tin sau realip, nên khai báo hoặc `include` **đủ bộ header cần thiết ở location thực sự dùng proxy_pass**, rồi xác minh backend nhận đúng. Tránh gửi thẳng header XFF do client tự khai mà không hiểu topology.

## 13. IP hash và WebSocket/kết nối dài

Một kết nối WebSocket sau HTTP Upgrade thường được gắn với **một backend trong suốt thời gian tunnel còn tồn tại**. Điều đó không có nghĩa các lần reconnect sẽ luôn về backend cũ: nếu client đổi IP, backend lỗi hoặc upstream thay đổi, lần kết nối mới có thể sang node khác.

Với SSE (Server-Sent Events), mỗi kết nối SSE dài thường chỉ được chọn backend ở lúc bắt đầu HTTP request. Khi client reconnect, `ip_hash` được tính lại theo IP hiệu lực của request mới.

Với gRPC streaming, cơ chế proxy khác (`grpc_pass` và upstream liên quan) có thể có cách xử lý kết nối/stream riêng; không mặc nhiên áp dụng mọi `proxy_set_header` hoặc quy tắc HTTP `proxy_pass` cho gRPC. Cần kiểm tra module và chiến lược định tuyến đúng protocol.

**Khuyến cáo thiết kế:** nếu ứng dụng cần nối lại WebSocket/SSE, hãy có cơ chế nhận dạng phiên, resume token, replay/cursor hoặc kho trạng thái chung khi cần; `ip_hash` đơn độc không bảo đảm dữ liệu stream không mất.

## 14. Tình huống vận hành và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| Tất cả request vào một backend dù có nhiều node | Origin chỉ thấy một IP edge; NAT lớn; upstream khác down | Log `$remote_addr`, `$realip_remote_addr`, `$upstream_addr` |
| Tăng backend nhưng phân phối vẫn lệch | Số khóa IP hiệu lực nhỏ, hot NAT/CGNAT, lưu lượng không đều | Nhóm traffic theo ba octet đầu IPv4 và volume |
| Client cùng IP public bị phân cùng node | NAT đang chia sẻ IP, ip_hash làm đúng theo khóa | Cân nhắc session ngoài node hoặc thuật toán khác |
| Hai IPv4 khác nhau nhưng cùng backend | Cùng ba octet đầu, hoặc collision qua số node hữu hạn | Đọc IPv4 và nhóm /24; không mặc định lỗi |
| Đổi Wi-Fi sang 4G thì mất đăng nhập | IP mới hash sang node khác; session RAM | Dùng session store chung/cơ chế auth stateless hợp lệ |
| IP trong XFF đa dạng nhưng backend vẫn dồn một node | Chưa bật realip, Nginx còn hash peer của edge | Xem `$remote_addr` sau realip chứ không chỉ XFF |
| Bật realip xong rate limit bất thường | Trusted proxy cấu hình sai, NAT chung hoặc IP giả | Kiểm tra trust chain, limiter key, lưu lượng test |
| Client có thể chọn node bằng XFF tự khai | `set_real_ip_from` quá rộng hoặc listener bypass edge | Thu hẹp trusted CIDR; bảo vệ origin khỏi direct access |
| Không còn sticky sau khi thêm/bớt backend | Mapping hash thay đổi | Đánh giá thay đổi topology, dùng `down` khi cần bảo trì |
| Session mất khi node backend hỏng | Không có kho session chung và không có failover state | Chia sẻ/trừu tượng hóa session, thiết kế reconnect |
| Một địa chỉ IPv6 chuyển node sau một thời gian | IPv6 privacy address đổi | Không xem IPv6 là session identity bất biến |
| CDN thêm IP egress mới thì mapping đổi | Origin thấy IP CDN hoặc trust list chưa cập nhật | Kiểm tra CIDR CDN, cập nhật có kiểm soát, xác minh peer |
| WebSocket reconnect sang node khác | IP/backend state hoặc mapping thay đổi | Thiết kế resume và shared state, kiểm thử reconnect |
| Log hiển thị IP thật nhưng upstream phân phối vẫn không đều | Hot clients, NAT, /24 IPv4, trọng số và lỗi node | Đo request/node theo khóa, không chỉ số IP duy nhất |
| Nginx chọn đúng node nhưng API trả 502/504 | Backend/network/timeout, không phải riêng ip_hash | Đọc error log, health check, upstream status |

## 15. Quy trình triển khai và kiểm chứng từng bước

Một thay đổi liên quan `ip_hash`/realip nên được thực hiện theo thứ tự:

1. **Vẽ topology:** client → NAT/CGNAT → CDN/edge → origin Nginx → app. Ghi rõ nơi kết thúc TLS, nơi tạo XFF và peer trực tiếp ở mỗi hop.
2. **Xác định IP hiệu lực hiện tại:** log `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for`, `$upstream_addr`; phân biệt IP edge, IP NAT và IP client quan sát.
3. **Kiểm tra chuỗi tin cậy:** chỉ `set_real_ip_from` cho proxy thực sự được phép kết nối; kiểm tra firewall/bypass và hành vi ghi đè XFF ở ingress.
4. **Kiểm tra IPv4 /24:** nhóm địa chỉ theo ba octet đầu để dự đoán phần lưu lượng có khóa `ip_hash` giống nhau.
5. **Kiểm tra IPv6 và đổi IP:** thử request khi người dùng chuyển mạng/IPv4↔IPv6; không kỳ vọng sticky theo tài khoản.
6. **Kiểm tra node lỗi và thay topology:** thử backend `down`, error/retry, thay số node trên môi trường kiểm thử; xem ảnh hưởng session.
7. **Xem chính sách app:** session storage, auth, cookie, WebSocket/SSE reconnect, dữ liệu riêng của node.
8. **Lập bảng kết quả kỳ vọng:** với từng IP/key, node đã chọn, volume, HTTP status và response time; đo phân phối **theo request**, không chỉ theo số client.
9. **Chạy kiểm tra cấu hình:** `nginx -t` trước reload, `nginx -T` xem context và thứ tự các directive, dùng đúng Nginx instance.
10. **Quan sát sau thay đổi:** log upstream, tỷ lệ lỗi, hot node, latency, rate limit, auth regressions và mức sử dụng CPU/RAM/connection.

Các lệnh Nginx thông dụng:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T

# Chỉ reload đúng instance sau khi nginx -t thành công:
sudo nginx -s reload
```

Một bài test `curl` chỉ chứng minh request lab đã chọn node nào tại thời điểm đó. **Không suy ra từ vài request rằng thuật toán sẽ cân đều toàn bộ mạng Internet.** Muốn đánh giá mức cân bằng, hãy dùng mẫu traffic đại diện cho phân bố IP/NAT thực tế và đo request mỗi node trong đủ thời gian.

## 16. Câu hỏi tự kiểm tra và đáp án

**Câu 1.** Nginx `ip_hash` có phân biệt chính xác hai IPv4 `198.51.100.7` và `198.51.100.210` không?

**Đáp án:** Không theo khóa địa chỉ IPv4 của `ip_hash`: cả hai có ba octet đầu `198.51.100` nên cùng đầu vào hash trong điều kiện tương ứng.

**Câu 2.** Hai IPv4 thuộc hai `/24` khác nhau có chắc được phân vào hai backend khác nhau không?

**Đáp án:** Không. Chúng có khóa khác nhau nhưng có thể ánh xạ tới cùng một backend, đặc biệt khi nhóm chỉ có vài node.

**Câu 3.** Mười nghìn người dùng sau một IP CGNAT có chắc được chia đều giữa bốn backend `ip_hash` không?

**Đáp án:** Không. Vì các kết nối có thể dùng cùng IP public, `ip_hash` có xu hướng dồn request vào một node, không chia theo từng tài khoản.

**Câu 4.** Origin nằm sau một edge Nginx. Log `X-Forwarded-For` có nhiều client IP khác nhau, còn `$remote_addr` luôn là IP edge. `ip_hash` có tự dùng phần XFF không?

**Đáp án:** Không. Cần cơ chế realip/trusted proxy phù hợp để địa chỉ client **hiệu lực** phản ánh nguồn đã xác minh; chỉ có XFF raw chưa đủ.

**Câu 5.** Bật `set_real_ip_from 0.0.0.0/0;` để “sửa nhanh” việc Nginx log toàn IP edge có an toàn không?

**Đáp án:** Không. Điều đó có thể cho client không tin cậy giả IP qua header, ảnh hưởng `ip_hash`, ACL, limiter và log.

**Câu 6.** Sau khi cấu hình realip đúng, nhiều người dùng chung router NAT còn cùng khóa `ip_hash` không?

**Đáp án:** Có thể vẫn cùng khóa, vì realip chỉ khôi phục IP public mà edge thấy, không khôi phục IP riêng của từng thiết bị sau NAT.

**Câu 7.** Tại sao một user đổi từ Wi-Fi sang mạng di động có thể đăng nhập lại dù cả hai backend đều khỏe?

**Đáp án:** IP/khóa hash đổi làm request sang backend khác; nếu session chỉ nằm ở node cũ thì state không có ở node mới. Cần session store chung hoặc kiến trúc session phù hợp.

**Câu 8.** Khi một backend tạm bảo trì, vì sao có thể đặt `down` thay vì xóa dòng `server` khỏi upstream?

**Đáp án:** Giữ slot trong danh sách hash theo hướng dẫn Nginx, hạn chế remapping không cần thiết. Tuy vậy request của node down vẫn được xử lý ở node khác; session RAM trên node down không tự theo sang.

**Câu 9.** Hai request có `X-Forwarded-For` khác nhau nhưng cùng nguồn TCP loopback, không bật realip. Kết quả backend có nhất thiết khác không?

**Đáp án:** Không. IP hiệu lực của Nginx vẫn là loopback nên `ip_hash` thường chọn cùng node khi upstream ổn định.

**Câu 10.** `ip_hash` có phải là cơ chế bảo mật xác định người dùng đang đăng nhập không?

**Đáp án:** Không. IP có thể bị chia sẻ, thay đổi và không mang danh tính. Cần xác thực và phân quyền độc lập tại ứng dụng.

**Câu 11.** IPv6 dùng toàn bộ địa chỉ trong `ip_hash`. Vậy IPv6 bảo đảm sticky theo một thiết bị không?

**Đáp án:** Không. Privacy addresses, chuyển mạng, thay đổi đường ra hoặc proxy có thể làm IP hiệu lực đổi theo thời gian.

**Câu 12.** Một hệ thống chuyển sang `hash $cookie_route_key consistent;` thì đã giải quyết hoàn toàn việc mất session khi node lỗi chưa?

**Đáp án:** Chưa. Khóa cookie cần được quản lý và xác thực phù hợp, còn node lỗi vẫn có thể làm mất state chỉ nằm trong RAM của node đó. Kho session chung hoặc phương án failover vẫn cần thiết.

## 17. Ghi nhớ khi chọn chiến lược cân bằng tải

Khi thấy phân phối `ip_hash` bất thường, **đừng bắt đầu bằng việc tăng số backend**. Hãy xác nhận:

- Nginx hash **địa chỉ client hiệu lực nào**?
- Có **CDN/LB** phía trước làm địa chỉ thành IP proxy không?
- Có **NAT/CGNAT** khiến nhiều người chia sẻ IP không?
- Với IPv4, bao nhiêu lưu lượng thuộc cùng **ba octet đầu**?
- Trusted proxies có được xác định hẹp và đúng không; XFF có thể bị giả không?
- Nếu chọn sang node khác, ứng dụng có vẫn xử lý được session và dữ liệu không?

**Kết luận:** `ip_hash` là một phương pháp **affinity theo thông tin địa chỉ mạng**. NAT làm nhiều người dùng dùng chung IP; ba octet đầu IPv4 làm thêm nhiều địa chỉ khác nhau cùng khóa; proxy phía trước có thể che mất IP client; còn realip chỉ hữu ích khi được cấu hình với một trust boundary thật sự an toàn. Muốn hệ thống cân bằng và bền vững, hãy đo traffic theo khóa IP thực, kiểm tra topology và ưu tiên thiết kế session/failover độc lập với một địa chỉ mạng có thể thay đổi.

## Tài liệu tham khảo

- [Nginx — ngx_http_upstream_module: ip_hash](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#ip_hash)
- [Nginx — ngx_http_upstream_module: hash](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#hash)
- [Nginx — ngx_http_upstream_module: least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn)
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [RFC 6598 — Shared Address Space (CGNAT)](https://www.rfc-editor.org/rfc/rfc6598)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
