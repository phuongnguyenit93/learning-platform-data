# Thêm máy chủ dự phòng bằng backup và tạm loại máy chủ bằng down

## 1. Bài toán: cần một backend dự phòng nhưng không muốn chia tải hằng ngày

Giả sử Nginx đứng trước một API có hai máy chủ chính và một máy chủ dự phòng:

| Vai trò | Địa chỉ nội bộ | Mong muốn |
| --- | --- | --- |
| Primary A | `10.0.1.11:3000` | Nhận request trong điều kiện bình thường. |
| Primary B | `10.0.1.12:3000` | Cùng phục vụ request bình thường. |
| Standby C | `10.0.1.13:3000` | Chỉ xử lý khi **không còn primary khả dụng**. |

Khi cần bảo trì Primary A, người vận hành muốn **ngừng phân phối request mới** đến nó, nhưng vẫn tiếp tục chạy Primary B. Đồng thời, Standby C phải duy trì trạng thái dự phòng, không được tự nhiên trở thành backend thứ hai trong lúc Primary B còn hoạt động.

Hai tham số của directive `server` trong khối `upstream` đáp ứng hai yêu cầu này:

- **`backup`**: đánh dấu một server là **dự phòng**. Nginx chuyển request tới nhóm backup khi các server chính không khả dụng theo trạng thái mà Nginx quan sát/quản lý.
- **`down`**: đánh dấu một server là **không khả dụng theo cấu hình**, để Nginx loại nó khỏi việc chọn backend cho request mới cho đến khi cấu hình được thay đổi hoặc có thao tác điều khiển phù hợp.

Cả hai đều là **tham số cấu hình của upstream server**, không phải HTTP response status, không phải cơ chế “tắt máy” trên hệ điều hành và cũng không tự tạo health check chủ động.

Bài thuộc chương **Cân bằng tải** của mô-đun **NETWORK_PROXY_NGINX**, về thực hành Nginx làm web server và reverse proxy với `virtual host`, `location`, `upstream`, TLS/HTTPS và các cơ chế như cache, WebSocket, gRPC, logging, kiểm soát truy cập, rate limiting và chẩn đoán backend.

**Mục tiêu học tập:** Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **primary**, **backup**, **down** và backend tạm thời bị Nginx đánh dấu không khả dụng do lỗi.
2. Cấu hình nhiều server chính, một hoặc nhiều server dự phòng bằng `backup`.
3. Dùng `down` để bảo trì một backend mà không thay đổi cổng public hay rewrite URL.
4. Hiểu mối quan hệ giữa `max_fails`, `fail_timeout` và `proxy_next_upstream` trong tình huống failover.
5. Kiểm thử chính xác các trạng thái: bình thường, một primary bị `down` và mọi primary bị `down`.
6. Tránh nhầm lẫn giữa backup, active health checks, session persistence và khả năng thay thế hoàn toàn của ứng dụng.
7. Quan sát `$upstream_addr`, `$upstream_status` và error log để xác định backend nào phục vụ request.

## 2. Mô hình phân phối tải của Nginx

Nginx ở đây đóng vai HTTP reverse proxy:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS /api/"| N["Nginx\nVirtual host + location"]
    N --> U["upstream api_cluster"]
    U -->|"Bình thường"| A["Primary A\n10.0.1.11:3000"]
    U -->|"Bình thường"| B["Primary B\n10.0.1.12:3000"]
    U -. "Khi tất cả primary unavailable" .-> S["Backup C\n10.0.1.13:3000"]
~~~

Nginx nhận HTTP request trên listener công khai, chọn `server_name` và `location`, rồi `proxy_pass` gửi request tới nhóm upstream. **Các dòng `server` trong `upstream` định nghĩa backend, không phải các virtual host HTTP**.

Ví dụ:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://api_cluster;
    }
}
~~~

Trong ngữ cảnh `http`, hai server đầu là primary. Server có `backup` được dùng khi các primary không khả dụng. Nginx không dành mặc định 1/3 traffic cho C chỉ vì có tổng cộng ba dòng `server`.

Trong trường hợp sử dụng thuật toán mặc định **round robin**, các request mới được phân phối giữa những primary khả dụng. Kết quả trong một mẫu nhỏ không nhất thiết xen kẽ tuyệt đối A–B–A–B, nhất là khi có retry, kết nối dài, trạng thái lỗi hoặc nhiều worker.

## 3. Tham số backup: dự phòng thay vì chia tải bình thường

Cú pháp:

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

**Ý nghĩa:** C được khai báo là một backend **backup** của nhóm upstream. Nginx ưu tiên những primary còn khả dụng; khi các primary không còn khả dụng theo cơ chế lựa chọn/failure của Nginx, nó có thể gửi request tới backup.

### 3.1. Backup không phải backend có trọng số thấp

Hai cấu hình này **không tương đương**:

~~~nginx
# C là backup: không tham gia chia tải thông thường.
upstream standby_example {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

~~~nginx
# C vẫn là primary với trọng số nhỏ.
upstream weighted_example {
    server 10.0.1.11:3000 weight=5;
    server 10.0.1.12:3000 weight=5;
    server 10.0.1.13:3000 weight=1;
}
~~~

Ở `weighted_example`, C vẫn có thể nhận một phần lưu lượng trong điều kiện bình thường. Ở `standby_example`, C không được chọn như một primary chỉ vì nó có tài nguyên rảnh.

**Không dùng `weight=1` thay cho `backup` nếu yêu cầu nghiệp vụ là “chỉ chuyển sang C khi primary không dùng được”.**

### 3.2. Một primary lỗi không nhất thiết kích hoạt backup

Giả sử A không khả dụng, B vẫn khỏe:

~~~mermaid
flowchart LR
    N["Nginx upstream"] -. "A không khả dụng" .-> A["Primary A\nOUT"]
    N -->|"Primary vẫn còn"| B["Primary B\nACTIVE"]
    N -. "Chưa cần dùng" .-> C["Backup C\nSTANDBY"]
~~~

Khi B vẫn được xem là khả dụng, request mới có thể tiếp tục dồn vào B. C không tự tham gia gánh tải song song với B. Nếu B không đủ công suất để gánh toàn bộ traffic, việc chỉ có một backup **không tự giải quyết yêu cầu mở rộng công suất**.

Cần phân biệt hai mục tiêu:

- **High availability (dự phòng):** C chỉ vào cuộc khi không có primary khả dụng.
- **Load distribution (chia tải):** nhiều backend chủ động phục vụ song song.

Một hệ thống có thể cần cả hai, nhưng `backup` không đồng nghĩa “thêm một primary nhưng ít traffic hơn”.

### 3.3. Nhiều backup server

Có thể khai báo nhiều server dự phòng:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;

    server 10.0.1.13:3000 backup;
    server 10.0.1.14:3000 backup;
}
~~~

Những server backup có thể là tập để Nginx lựa chọn khi không còn primary khả dụng. Không suy diễn rằng thứ tự khai báo tương ứng thứ tự ưu tiên cố định C rồi D trong mọi request và mọi bản Nginx.

**Giới hạn thuật toán:** tham số `backup` không dùng được cùng một số phương pháp cân bằng tải như `hash`, `ip_hash` và `random` theo quy tắc của upstream HTTP Nginx. Vì vậy, nếu đang dùng consistent hashing hoặc IP affinity, hãy kiểm tra tương thích thuật toán trước khi thêm `backup`; đừng xem việc đổi sang round robin là một thay đổi vô hại đối với session/cache locality.

## 4. Tham số down: chủ động loại backend khỏi việc chọn server

Cú pháp:

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

Ở cấu hình này:

- Primary A được đánh dấu **down** và không được Nginx chọn cho các request upstream mới theo cấu hình hiện tại.
- Primary B vẫn khả dụng, nên tiếp tục phục vụ traffic.
- Backup C **chưa cần được chọn**, vì còn Primary B.

`down` thường được dùng khi:

- Bảo trì hệ điều hành/ứng dụng trên backend A.
- Cô lập một replica có dữ liệu lỗi hoặc đang nâng cấp phiên bản.
- Tạm rút một backend khỏi nhóm mà vẫn giữ nguyên địa chỉ và metadata trong cấu hình, giúp dễ đưa trở lại.
- Giữ một entry của nhóm `ip_hash` khi muốn tạm loại backend để hạn chế thay đổi cách ánh xạ client IP theo cách triển khai tương ứng.

**`down` không gửi lệnh stop tới tiến trình backend.** Server A có thể vẫn chạy và trả 200 nếu bạn `curl` trực tiếp đến nó; chỉ Nginx được cấu hình để không chọn A khi proxy qua upstream group.

### 4.1. down khác backend lỗi kết nối

| Trạng thái | Ai tạo ra? | Nginx có tự thử lại sau một khoảng thời gian? |
| --- | --- | --- |
| `server ... down;` | Người quản trị hoặc cấu hình điều khiển đã được áp dụng. | Không tự xóa `down` chỉ vì backend khỏe trở lại. |
| Backend bị đánh dấu tạm không khả dụng bởi `max_fails`/`fail_timeout` | Nginx quan sát các lần thất bại theo chính sách. | Có thể đưa backend vào lựa chọn thử lại sau thời gian được cấu hình; kết quả phụ thuộc request thực tế và trạng thái backend. |
| Backend service dừng nhưng Nginx chưa quan sát lỗi | Sự cố bên ngoài Nginx. | Nginx có thể vẫn thử kết nối và chỉ nhận ra thất bại qua traffic. |
| Active health check đánh giá unhealthy | Cơ chế kiểm tra sức khỏe được triển khai/hỗ trợ riêng. | Phụ thuộc cấu hình health check; không phải do `down` tự động. |

Khi đổi cấu hình tĩnh từ `down` trở lại không có `down`, Nginx cần **nạp cấu hình mới** qua reload/restart theo quy trình vận hành. Với những sản phẩm hoặc cơ chế điều khiển upstream động, việc thay trạng thái có thể được thực hiện theo API riêng; điều đó không làm mất ý nghĩa của `down` trong ví dụ cấu hình tĩnh.

### 4.2. Vì sao không xóa luôn dòng server?

Khi bảo trì A, cách dễ thấy là xóa:

~~~nginx
server 10.0.1.11:3000;
~~~

Nhưng `down` giữ entry ngay trong file, cho phép kiểm toán những server thuộc pool, khôi phục dễ hơn và trong một số phương pháp hashing giúp giữ cấu trúc ánh xạ thay vì bỏ hẳn phần tử.

Dù vậy, `down` không bảo toàn được mọi session hoặc request đang chạy. Ứng dụng có state chỉ nằm ở bộ nhớ của A cần một chiến lược session/data riêng nếu request sau đó chuyển sang B.

### 4.3. Khi tất cả primary đều down

~~~nginx
upstream app_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000 down;
    server 10.0.1.13:3000 backup;
}
~~~

Không còn primary được chọn; Nginx có thể sử dụng C, vì đây là **backup** còn khả dụng. Đây là trạng thái dễ quan sát nhất để kiểm chứng `backup` bằng cấu hình mà không phải cố tình dừng các dịch vụ thật.

Nếu **backup cũng lỗi hoặc không khả dụng**, Nginx không thể tạo ra một backend khỏe từ hư không. Request có thể thất bại với **502 Bad Gateway** hoặc một lỗi liên quan tùy tình huống và cấu hình.

## 5. backup và down trong một ma trận hành vi

Giả sử pool có hai primary A/B và một backup C, không có yếu tố retry đặc biệt làm sai lệch quan sát:

| A | B | C | Backend Nginx có thể chọn cho request mới |
| --- | --- | --- | --- |
| Khả dụng | Khả dụng | `backup`, khỏe | A hoặc B; C đứng dự phòng. |
| `down` | Khả dụng | `backup`, khỏe | B; C tiếp tục đứng dự phòng. |
| Khả dụng | `down` | `backup`, khỏe | A; C tiếp tục đứng dự phòng. |
| `down` | `down` | `backup`, khỏe | C là lựa chọn dự phòng. |
| Tạm bị đánh dấu failed | Khả dụng | `backup`, khỏe | Chủ yếu B; C chưa cần vào cuộc. |
| Không còn primary khả dụng | Không còn primary khả dụng | Backup cũng lỗi | Không còn server phù hợp; request có thể thất bại. |

**Điểm phân biệt:** `backup` quy định **vai trò lựa chọn**; `down` quy định **tình trạng không được chọn** của một entry. Chúng không phải hai cách viết khác nhau cho cùng một tính năng.

Không nên coi mã HTTP từ backend là “server unavailable” trong mọi trường hợp. Nginx chỉ đánh dấu một lần thử là không thành công theo những điều kiện của module proxy và `proxy_next_upstream`/các directive liên quan, giải thích ở phần sau.

## 6. max_fails và fail_timeout: lỗi nào khiến primary tạm không khả dụng?

Khi không dùng `down`, Nginx HTTP upstream có thể phát hiện **một số lỗi thụ động (passive)** bằng cách quan sát request thật.

Ví dụ:

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:3000 backup;
}
~~~

Theo cách hiểu cơ bản:

- `max_fails=2`: ngưỡng số lần thử thất bại được tính cho một server trong khoảng quan sát.
- `fail_timeout=15s`: khoảng thời gian dùng để đếm những lần thất bại, đồng thời là khoảng thời gian server bị đánh dấu không khả dụng sau khi vượt ngưỡng.
- Sau khoảng này, Nginx có thể thử server lại qua request theo điều kiện lựa chọn thực tế.

Không nên nghĩ rằng Nginx có một daemon tự ping backend liên tục để xác nhận sức khỏe chỉ vì bạn đặt `max_fails`. Đây là cơ chế **dựa trên lưu lượng thực**, không phải active health check.

### 6.1. Các thất bại được đếm như thế nào?

Trong HTTP proxy, `proxy_next_upstream` quyết định những tình huống mà Nginx có thể thử chuyển request sang server tiếp theo, đồng thời tham gia định nghĩa một lần thử **không thành công** để đánh giá `max_fails`.

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 3;
}
~~~

Ý nghĩa:

- `error`: có lỗi khi thiết lập kết nối, chuyển request hoặc đọc response header.
- `timeout`: có timeout trong những thao tác tương ứng.
- `http_502`, `http_503`, `http_504`: khi backend trả những HTTP status được liệt kê, Nginx có thể xem chúng là điều kiện để thử server khác trước khi phản hồi client, nếu còn có thể retry.
- `proxy_next_upstream_tries 3`: giới hạn số lần thử upstream theo cấu hình này; không bảo đảm có ba backend khả dụng.

Theo ngữ nghĩa Nginx HTTP proxy, những trường hợp như `error`, `timeout` và `invalid_header` được xem là lần thử không thành công theo định nghĩa thất bại ngay cả khi không được liệt kê ở `proxy_next_upstream`; một số HTTP status chỉ được tính là thất bại nếu được liệt kê tương ứng. `http_403` và `http_404` không phải dấu hiệu tự động “server hỏng”.

**Không coi HTTP 500/502/503/504 là cùng một ý nghĩa vận hành**: ứng dụng có thể cố tình trả 503 bảo trì; một lỗi mạng có thể khiến Nginx tự tạo 502; hoặc backend trả 404 cho một tài nguyên không tồn tại mà server vẫn hoàn toàn khỏe.

### 6.2. Mối quan hệ giữa retries và backup

Khi một primary gặp lỗi thuộc điều kiện có thể retry, Nginx có thể thử **primary khác** trong cùng nhóm. Backup được xem đến khi các primary không khả dụng theo trạng thái lựa chọn tương ứng. Điều này có nghĩa:

1. Một kết nối lỗi chưa chắc khiến C lập tức nhận request.
2. Nếu B còn khả dụng, Nginx có thể thử B trước.
3. Sau khi cả A và B không còn được xem là khả dụng, C mới trở thành backend dự phòng.
4. Những request tiếp theo có thể có kết quả khác nhau khi trạng thái fail/passive health thay đổi.

Không thể dự đoán failover chỉ từ một dòng `backup` mà bỏ qua `proxy_next_upstream`, số primary, trạng thái lỗi và việc request đã bắt đầu trả dữ liệu cho client hay chưa.

### 6.3. Cảnh báo quan trọng về nhóm chỉ có một server

Với **một server duy nhất trong nhóm** theo cách Nginx xét nhóm upstream, các tham số như `max_fails` và `fail_timeout` có thể bị bỏ qua theo ngữ nghĩa của Nginx vì không có server chính khác để chuyển sang. Khi thiết kế kiểm thử passive failure, hãy dùng một nhóm thực sự có nhiều ứng viên thích hợp và kiểm tra hành vi của bản Nginx đang sử dụng; đừng kết luận Nginx không hỗ trợ failure tracking chỉ từ một pool một backend.

### 6.4. Shared state giữa worker

Nginx có nhiều worker xử lý kết nối. Tùy cấu hình, trạng thái lỗi và bộ đếm của một upstream có thể là dữ liệu riêng theo worker hoặc được lưu trong shared memory zone của upstream:

~~~nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.1.11:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:3000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:3000 backup;
}
~~~

`zone` giúp các worker chia sẻ cấu hình và trạng thái runtime của nhóm upstream theo khả năng module/phiên bản. Nếu không có shared zone, những quan sát passive failure có thể khác nhau giữa worker, đặc biệt dưới tải và khi có ít lần thử lỗi. **`zone` không thay thế active health check** và không tự làm backend khỏe.

## 7. Backup không đồng nghĩa với kiểm tra sức khỏe chủ động

Một health check chủ động thường chủ động gửi request như `GET /health`, kiểm tra nội dung/status/timeout, rồi quyết định backend có được nhận traffic không. Nginx Open Source trong cấu hình upstream cơ bản thường dựa vào **passive checks**; các chức năng active health checks có thể đến từ NGINX Plus hoặc các bản build/module/kiến trúc khác.

Ví dụ, một backend vẫn **chấp nhận TCP connection và trả HTTP 200** cho `/` nhưng dịch vụ xử lý đơn hàng của nó thực tế không kết nối được database. Nếu Nginx không có tín hiệu lỗi được cấu hình để nhận diện, nó có thể tiếp tục cho rằng primary khả dụng và **không chuyển sang backup**.

Do đó, phải định nghĩa rõ “khỏe” cho ứng dụng:

| Mức kiểm tra | Có đủ để khẳng định API hoạt động? |
| --- | --- |
| TCP connect thành công | Chỉ cho biết socket đang nhận kết nối. |
| Backend trả header HTTP hợp lệ | Không bảo đảm business logic hoặc database khỏe. |
| HTTP 200 từ `/` | Có thể chỉ là trang mặc định. |
| Endpoint `/health` có kiểm tra dependency thiết yếu | Có ích hơn, nhưng phải cân nhắc chi phí/độ phụ thuộc của kiểm tra. |
| Request nghiệp vụ thật và metric lỗi | Cho bằng chứng thực tế, nhưng có thể chỉ phát hiện vấn đề sau khi client bị ảnh hưởng. |

**`backup` là một quy tắc ưu tiên, không phải lời hứa “tự failover mọi lỗi ứng dụng”.** Kế hoạch high availability cần phối hợp health checks, readiness, replication, capacity, giám sát và quy trình ứng cứu.

## 8. Kiểm soát khi bảo trì bằng down

Giả sử cần vá lỗi Primary A mà không cắt toàn bộ API.

### 8.1. Trước bảo trì

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

### 8.2. Trong bảo trì Primary A

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000 down;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

A không nhận request mới qua nhóm Nginx này, B vẫn là primary khả dụng và C chờ dự phòng.

### 8.3. Kiểm tra và reload đúng instance

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ reload nếu `nginx -t` thành công.** Trên hệ thống không dùng systemd, cần thay `systemctl` bằng cơ chế reload phù hợp, chẳng hạn Nginx master được quản lý bằng container orchestrator.

Sau reload, phải kiểm tra **request thực** và log để biết cấu hình đã được nạp. `nginx -t` chỉ chứng minh cấu hình hợp lệ về mặt cú pháp/thiết lập cơ bản, không xác nhận backend B còn đủ công suất.

### 8.4. Khôi phục A

Khi A đã qua kiểm tra sức khỏe, bỏ `down` và reload một lần nữa:

~~~nginx
server 10.0.1.11:3000;
~~~

Nên đưa backend trở lại **theo kế hoạch**, giám sát response 5xx, latency và database/session compatibility. Nếu A được nâng cấp phiên bản không tương thích B/C, chỉ xóa `down` không làm chúng đồng bộ về chức năng.

### 8.5. down và long-lived connections

Một reload có thể đưa worker mới phục vụ traffic theo cấu hình mới, trong khi worker cũ và các kết nối đang mở được xử lý theo vòng đời graceful shutdown. Kết nối WebSocket, SSE hoặc một response gRPC/HTTP kéo dài có thể tiếp tục ở backend cũ một thời gian, hoặc bị chấm dứt theo timeout/lifecycle của deployment.

Vì thế, **`down` không phải lệnh cắt đứt tức thì mọi kết nối đã tồn tại**. Nếu bảo trì cần đảm bảo A không còn bất kỳ connection nào, phải có quy trình drain, theo dõi active connections, timeout và kế hoạch chuyển/reconnect ở ứng dụng.

## 9. Cảnh báo về thuật toán cân bằng tải và session affinity

### 9.1. Round robin: mặc định và dễ thử

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

Không chỉ định thuật toán khác thì Nginx thông thường sử dụng round robin cho những primary khả dụng. Đây là mô hình phù hợp để học quy tắc `backup`.

### 9.2. least_conn vẫn cần hiểu trạng thái backend

~~~nginx
upstream api_pool {
    least_conn;

    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}
~~~

`least_conn` ưu tiên backend có số kết nối đang hoạt động ít hơn theo cơ chế/weight của thuật toán. Dù vậy, C vẫn mang vai trò backup; nó không trở thành primary chỉ vì số connection của C bằng 0.

Với ứng dụng có request dài (SSE/WebSocket), số kết nối có thể là một tín hiệu tải hữu ích nhưng **không đồng nghĩa CPU/memory/độ trễ**. Một backend có ít kết nối hơn vẫn có thể nặng hơn do tính chất request.

### 9.3. ip_hash và down

`ip_hash` thường hướng các request từ một client IP tới cùng backend theo thuật toán, trong phạm vi khả năng và thay đổi pool. Khi cần tạm loại một server, Nginx có hướng dẫn sử dụng `down` để **giữ entry trong bảng hashing**, giảm xáo trộn ánh xạ so với xóa hẳn server:

~~~nginx
upstream sticky_example {
    ip_hash;

    server 10.0.1.11:3000;
    server 10.0.1.12:3000 down;
}
~~~

Ví dụ này **không có backup**, vì `backup` có hạn chế khi kết hợp với `ip_hash`. Nếu hệ thống dựa trên sticky sessions, đừng tự chuyển thuật toán chỉ để thêm backup mà không đánh giá ảnh hưởng tới session state, dữ liệu/cookie và routing. `down` cũng không bảo toàn session lưu trong bộ nhớ của server đã bị loại.

### 9.4. Giới hạn của các phương pháp khác

Tùy thuật toán và phiên bản Nginx, tham số `backup` có thể không được phép khi dùng `hash`, `ip_hash` hoặc `random`. Khi thay đổi cấu hình, **`nginx -t` là kiểm tra bắt buộc**, nhưng cần thêm test về behavior và session affinity; việc cú pháp hợp lệ không chứng minh ứng dụng giữ nguyên trải nghiệm.

## 10. Reverse proxy tới backup: giữ URI, headers và TLS nhất quán

Một backend dự phòng chỉ hữu ích nếu nó **nhận cùng hợp đồng request** và có thể tạo response tương thích với primary.

Ví dụ HTTP proxy:

~~~nginx
upstream api_pool {
    server 10.0.1.11:3000;
    server 10.0.1.12:3000;
    server 10.0.1.13:3000 backup;
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;
        proxy_next_upstream error timeout http_502 http_503 http_504;

        proxy_pass http://api_pool;
    }
}
~~~

Các IP nội bộ ở đây chỉ là **địa chỉ minh họa**. Đối với client HTTPS, listener 443 cần TLS/certificate phù hợp, không chỉ dòng `listen 80` của ví dụ HTTP. Việc Nginx đi tới backend qua `http://` hoặc `https://` là quyết định **riêng** với TLS phía client.

### 10.1. Không làm đổi đường dẫn khi failover

`proxy_pass http://api_pool;` không kèm phần URI. Trong trường hợp URI chưa được rewrite, request được chuyển tới backend với đường dẫn gốc theo quy tắc proxy. Khi Nginx chọn C thay A/B, **backend C cần hiểu cùng URL/method/body/header**.

Nếu muốn đổi prefix với `proxy_pass http://api_pool/;` trong một prefix location, đó là một thay đổi routing **áp dụng cho cả primary và backup**, không phải chỉ cho backup. Đừng dùng một URL backend khác với logic đường dẫn không tương thích rồi kỳ vọng `backup` tự chỉnh URI.

### 10.2. Host/X-Forwarded-For và bảo mật

Nếu API phân biệt tenant bằng HTTP Host, primary và backup phải áp dụng cùng cơ chế và trust boundary. `proxy_set_header Host $host;` chuyển hostname Nginx đang xử lý, còn `$proxy_add_x_forwarded_for` nối thông tin XFF hiện có; **không mặc định XFF đầu vào từ client là đáng tin**.

Nếu Nginx đứng sau LB/CDN, cấu hình Real IP/trusted proxies phải thống nhất trước khi dùng IP client cho access control hoặc `limit_req_zone $binary_remote_addr`. Khi failover, backend không được tự tin những giá trị header do client có thể giả mạo.

### 10.3. HTTPS tới backend

Nếu upstream dùng TLS:

~~~nginx
location / {
    proxy_pass https://api_tls_pool;
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Mẫu chỉ minh họa các directive cho chặng **Nginx → upstream**; cần khai báo `upstream api_tls_pool` và sử dụng các backend/certificates hợp lệ trong môi trường. `proxy_ssl_name` cần khớp tên được certificate upstream bao phủ. Khi backup là một hostname/certificate khác, phải thiết kế xác minh TLS cho **tất cả server trong pool**, không tắt verify chỉ vì backup dùng chứng chỉ khác.

### 10.4. Cache và giới hạn lưu lượng

Nếu cache Nginx lưu một response public, request mới có thể được phục vụ từ cache mà **không gọi upstream nào**. Do đó, việc thấy response 200 khi mọi primary bị `down` chưa chắc chứng minh backup được sử dụng. Trong lab nên không bật `proxy_cache` và quan sát `$upstream_addr`.

Giới hạn `limit_req` tại Nginx vẫn áp dụng trước khi request tới A/B/C theo cấu hình HTTP tương ứng. Việc failover không tự thay rate limit; nhưng khi chỉ còn một backend primary, tải lên backend đó có thể tăng mạnh. Cần có capacity planning và alert về lượng traffic dồn sang một server.

## 11. Lab tự chứa: Nginx mô phỏng hai primary và một backup

Bài thực hành này **không cần ba ứng dụng riêng**. Một instance Nginx đóng hai vai: **reverse proxy** ở `127.0.0.1:18080` và **ba backend giả lập** ở các cổng `18181`, `18182`, `18183`. Mỗi backend trả về nhãn khác nhau để xác định route.

**Điều kiện:** đã cài Nginx, có quyền sửa cấu hình và quản lý reload, các cổng này chưa bị chiếm, thư mục log khả dụng. Mẫu chỉ sử dụng loopback, phù hợp môi trường lab; không đặt listener thử nghiệm ra Internet.

### 11.1. Cấu hình lab ban đầu

Đặt đoạn dưới trong tệp được `http` include, ví dụ `conf.d/load-balancing-lab.conf` nếu cấu hình chính đã include `conf.d/*.conf`. **Không lồng thêm `http { ... }` nếu file đã nằm bên trong HTTP context.**

~~~nginx
log_format lb_debug
    'host=$host path=$request_uri '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

upstream api_lab_pool {
    server 127.0.0.1:18181;
    server 127.0.0.1:18182;
    server 127.0.0.1:18183 backup;
}

# Reverse proxy chính.
server {
    listen 127.0.0.1:18080;
    server_name api.lab.test;

    access_log /var/log/nginx/lb-lab-access.log lb_debug;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://api_lab_pool;
    }
}

# Primary A (backend giả lập).
server {
    listen 127.0.0.1:18181;
    server_name backend-a.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=primary-a uri=$request_uri\n";
    }
}

# Primary B (backend giả lập).
server {
    listen 127.0.0.1:18182;
    server_name backend-b.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=primary-b uri=$request_uri\n";
    }
}

# Backup C (backend giả lập).
server {
    listen 127.0.0.1:18183;
    server_name backend-c.lab.test;

    location / {
        default_type text/plain;
        return 200 "backend=backup-c uri=$request_uri\n";
    }
}
~~~

Các backend giả lập chỉ trả **200** và nhãn tên. Vì vậy lab dùng trạng thái `down` để chủ động tạo điều kiện chuyển sang backup, thay vì phụ thuộc lỗi ngẫu nhiên hoặc cơ chế passive health.

### 11.2. Nạp cấu hình an toàn

Trên Linux sử dụng systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Chỉ reload nếu `nginx -t` thành công.** Nếu Nginx chưa chạy cần dùng cơ chế start phù hợp; trong container không có systemd phải dùng cơ chế điều khiển Nginx của môi trường đó. Tìm listener `127.0.0.1:18080`, `18181`, `18182`, `18183`.

### 11.3. Thử bình thường: chỉ Primary A/B

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/health

curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Lặp nhiều request để quan sát:

~~~bash
for i in 1 2 3 4 5 6 7 8; do
    curl -s --resolve api.lab.test:18080:127.0.0.1 \
      "http://api.lab.test:18080/test-$i"
done
~~~

Body thường chứa `backend=primary-a` hoặc `backend=primary-b`, không có `backend=backup-c` khi cả hai primary khả dụng. Không cần kỳ vọng mỗi request xen kẽ tuyệt đối theo thứ tự, vì mục tiêu là nhận diện **nhóm backend được chọn**, không chứng minh một lịch round robin cứng trên tám request.

### 11.4. Thử tạm loại A bằng down

**Chỉ sửa đúng một dòng trong upstream lab**:

~~~nginx
upstream api_lab_pool {
    server 127.0.0.1:18181 down;
    server 127.0.0.1:18182;
    server 127.0.0.1:18183 backup;
}
~~~

Chạy `nginx -t` rồi reload hợp lệ. Gửi lại request:

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Kỳ vọng body là `backend=primary-b`. **Backup C chưa được sử dụng** vì B còn là primary được phép chọn. Có thể thử trực tiếp `http://127.0.0.1:18181/` và vẫn nhận response A: điều đó xác nhận `down` **không tắt backend A**, nó chỉ loại A khỏi pool proxy.

### 11.5. Thử tất cả primary down: backup vào cuộc

Thay upstream bằng:

~~~nginx
upstream api_lab_pool {
    server 127.0.0.1:18181 down;
    server 127.0.0.1:18182 down;
    server 127.0.0.1:18183 backup;
}
~~~

Kiểm tra cú pháp và reload:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

Thử request:

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  http://api.lab.test:18080/orders/42
~~~

Kết quả kỳ vọng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

backend=backup-c uri=/orders/42
~~~

Nginx vẫn nhận cùng hostname/cổng/URI của client, nhưng upstream chọn C. **`backup` không làm client chuyển URL** và không yêu cầu browser gửi request tới hostname khác.

### 11.6. Khôi phục A/B

Xóa `down` khỏi hai dòng primary trong pool lab, chạy `nginx -t` và reload. Gửi lại nhiều request: traffic được phân phối tới A/B, C quay về trạng thái backup.

Nếu kết quả vẫn là C, kiểm tra:

- Nginx có reload đúng instance/tệp cấu hình không?
- Có dòng `down` trong tệp hiệu lực không?
- Có một cấu hình upstream trùng tên hoặc server block khác đang nhận request không?
- Có cache/CDN trong đường đi không?
- Log `$upstream_addr` thực sự chỉ tới cổng nào?

### 11.7. Đối chiếu log upstream

~~~bash
sudo tail -n 50 /var/log/nginx/lb-lab-access.log
~~~

Ví dụ:

~~~text
host=api.lab.test path=/orders/42 status=200 upstream=127.0.0.1:18182 upstream_status=200 ...
host=api.lab.test path=/orders/42 status=200 upstream=127.0.0.1:18183 upstream_status=200 ...
~~~

Dòng thứ nhất tương ứng request được B phục vụ; dòng thứ hai tương ứng C. `$upstream_addr` là **bằng chứng trực tiếp hơn** so với chỉ HTTP status 200, bởi cả ba backend giả lập đều có thể trả 200.

Các log phụ thuộc tình huống và phiên bản Nginx. `$upstream_addr` hoặc `$upstream_status` có thể chứa nhiều phần tử nếu Nginx thử nhiều upstream trong một request. Khi một lần thử thất bại trước khi có status HTTP từ backend, hãy xem error log và chuỗi upstream để phân biệt.

## 12. Mở rộng lab: kiểm tra thất bại thật và retry

Lab `down` ở trên là phép thử **có thể lặp lại**, không bị ảnh hưởng thời điểm health check. Nhưng nó **không chứng minh đầy đủ** cách Nginx nhận biết backend bị lỗi ở runtime.

Để khảo sát passive failover, cần môi trường backend độc lập (container/tiến trình riêng) cho phép dừng từng backend mà không làm Nginx dừng theo. Khi đó:

1. Cấu hình hai primary và một backup.
2. Thiết lập `max_fails`/`fail_timeout` và `proxy_next_upstream` phù hợp.
3. Tạo request thực, sau đó dừng/tạo lỗi kết nối một primary.
4. Quan sát các request bị lỗi ban đầu và log “upstream server temporarily disabled” nếu có.
5. Khi cả hai primary bị Nginx đánh dấu không khả dụng, kiểm tra backup có được chọn hay không.
6. Khởi động lại các primary, chờ thời gian tương ứng, gửi request mới và xác minh hành vi phục hồi.

**Không dùng thao tác dừng Nginx** để giả lập một backend hỏng trong lab mà cả Nginx và ba backend đều chạy cùng process, vì điều đó sẽ dừng luôn reverse proxy và cả ba backend giả lập.

### Tránh khẳng định failover không gián đoạn

Dù có backup, một số request trong quá trình phát hiện lỗi có thể nhận 502/504, bị chậm hoặc timeout. Một response đã gửi một phần cho client (như SSE hoặc tải file lớn) không thể tự động “đổi backend giữa dòng” theo cách giữ nguyên response hoàn chỉnh.

Để cải thiện trải nghiệm, cần phối hợp readiness, retries an toàn, timeout phù hợp, circuit breaking ở lớp thích hợp, và khả năng reconnect/replay của ứng dụng khi cần.

## 13. Vấn đề với API có ghi dữ liệu, WebSocket, SSE và gRPC

### 13.1. POST/PUT không thể retry vô điều kiện

Nếu request `POST /orders` tới A đã ghi đơn hàng vào database rồi kết nối bị cắt trước khi response về Nginx, việc tự gửi lại request tới B/C có nguy cơ tạo **đơn hàng trùng**. Nginx `proxy_next_upstream` giới hạn retry theo tình huống và phương thức; nhưng an toàn nghiệp vụ cần idempotency key, transaction semantics hoặc thiết kế riêng.

Không bật các lựa chọn retry dành cho phương thức không idempotent chỉ vì muốn failover mạnh hơn. Cần thử request có body lớn, timeout sau khi gửi một phần và các lỗi network thực.

### 13.2. WebSocket và SSE là kết nối dài

Với WebSocket/SSE, Nginx chọn backend khi kết nối hoặc HTTP request streaming được bắt đầu. Khi backend đó `down` sau reload hoặc crash, kết nối đã tồn tại **không tự di cư** sang C mà không gián đoạn.

- WebSocket client thường phải reconnect và xác thực lại.
- SSE `EventSource` thường tự reconnect; nếu cần không mất event, dùng ID và cơ chế replay.
- Nếu session/state chỉ nằm trên A, C có thể thiếu trạng thái cần thiết.

Cần kiểm tra khả năng drain và load balancing cho kết nối dài; không suy ra số request/giây phản ánh đủ số connection đang hoạt động.

### 13.3. gRPC

gRPC dùng HTTP/2 với cơ chế streaming riêng, thường proxy bằng `grpc_pass` và các directive liên quan. Không dùng ví dụ `proxy_pass` HTTP thông thường để kết luận Nginx sẽ retry và failover gRPC streaming theo cùng cách. Cần kiểm tra phiên bản/module Nginx, chính sách retry gRPC và client phù hợp.

## 14. Tính đúng đắn của backup ở cấp dữ liệu và công suất

**Một máy chủ có thể sống nhưng không thực sự dùng được làm dự phòng.** Trước khi đặt `backup`, hãy xác nhận:

| Khía cạnh | Câu hỏi |
| --- | --- |
| Phiên bản ứng dụng | C có tương thích API/schema với A/B không? |
| Database | C dùng cùng nguồn dữ liệu hoặc replica được đồng bộ đủ chưa? |
| Session | Session/cookie có thể dùng trên C không, hay bị giữ trong RAM của A/B? |
| Secrets/keys | C có khóa ký JWT, khóa mã hóa và biến môi trường đúng không? |
| Dependencies | C truy cập được database, message broker, object storage và dịch vụ xác thực không? |
| TLS/backend protocol | C có đúng HTTP/TLS/gRPC/WebSocket contract như primary không? |
| Capacity | C có gánh nổi lưu lượng khi **cả A và B** ngừng không? |
| Network | Nginx có route/firewall/DNS tới C không? |
| Logging/observability | C có ghi cùng trace ID và metric như primary không? |
| Rollback | Có quy trình đưa A/B trở lại mà không mất/nhân đôi dữ liệu không? |

`backup` chỉ điều khiển một phần quyết định chọn server. Nó không giải quyết sao chép dữ liệu, nhất quán phân tán, mở rộng capacity, đăng nhập hoặc bảo trì schema.

Đối với lưu lượng quan trọng, cần thử kịch bản **chỉ còn C** ở lưu lượng gần thực tế trước khi coi hệ thống đáp ứng mục tiêu HA.

## 15. Chẩn đoán: tại sao backup không nhận traffic?

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| C không nhận request bình thường | Đây chính là hành vi của `backup`. | Xác nhận yêu cầu là standby hay primary chia tải. |
| A đã down nhưng C vẫn không nhận | B còn là primary khả dụng. | Xem trạng thái toàn bộ primary. |
| C không nhận dù A/B có HTTP 500 | Các mã lỗi không nhất thiết bị coi là upstream failure theo chính sách. | Kiểm tra `proxy_next_upstream`, `max_fails` và log. |
| C không nhận dù app A/B “không khỏe” | A/B vẫn accept TCP/HTTP và không có health check phát hiện lỗi nghiệp vụ. | Bổ sung readiness/health check thích hợp. |
| Nginx trả 502 khi A/B lỗi | C cũng không reachable, chưa được đánh dấu đúng, hoặc request không thể retry. | Kiểm tra error log, kết nối C, số lần retry. |
| `down` xong vẫn thấy A trong log | Reload sai instance/file, log cũ hoặc long-lived connection vẫn tồn tại. | `nginx -T`, timestamp log, state worker/reload. |
| Bị lỗi cú pháp khi kết hợp `backup` và thuật toán | Thuật toán không hỗ trợ `backup` trong cấu hình đang dùng. | Kiểm tra tài liệu hỗ trợ và dùng mô hình phù hợp. |
| Nginx tạm loại server “không đúng lúc” | Passive failures từ timeout/kết nối/chính sách đã đạt ngưỡng; nhiều worker khác state. | `max_fails`, `fail_timeout`, `zone` và upstream error log. |
| Số request B tăng đột ngột khi A down | Backup không chia tải khi B còn khả dụng. | Capacity plan, chủ động bổ sung primary hoặc cơ chế scaling. |
| C trả 200 nhưng API lỗi nghiệp vụ | C không có cùng dữ liệu, secrets hoặc schema. | Kiểm tra readiness và tính tương thích ứng dụng. |
| Cache vẫn trả 200 khi tất cả backend lỗi | Response đến từ cache, không phải C. | Xem `$upstream_cache_status` và `$upstream_addr`. |
| WebSocket/SSE bị ngắt lúc bảo trì | Kết nối dài cũ không tự chuyển sang backend mới. | Drain + reconnect/session/replay. |

### Logging tối thiểu để biết backend nào được chọn

Trong `http`:

~~~nginx
log_format upstream_choice
    'host=$host request="$request" '
    'status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time="$request_time" '
    'cache="$upstream_cache_status"';
~~~

Trong server block:

~~~nginx
access_log /var/log/nginx/upstream-choice.log upstream_choice;
~~~

- `$upstream_addr`: địa chỉ backend đã được liên hệ; có thể có nhiều địa chỉ nếu retry.
- `$upstream_status`: mã status phản hồi từ upstream khi có, có thể biểu diễn nhiều lần thử.
- `$upstream_connect_time`: thời gian kết nối upstream, giúp nhận diện timeout kết nối.
- `$upstream_response_time`: thời gian phản hồi upstream theo ngữ cảnh request, không phải chỉ thời gian xử lý nghiệp vụ.
- `$upstream_cache_status`: phân biệt HIT/BYPASS/MISS khi có proxy cache.

Không ghi token, cookie hoặc dữ liệu nhạy cảm vào access log một cách không kiểm soát; route có query string có thể mang bí mật. Các biến thời gian và số lần thử cũng cần được đối chiếu với error log khi chẩn đoán.

## 16. Quy trình triển khai và rollback có kiểm chứng

Một thay đổi `backup`/`down` cần được xử lý như một thay đổi routing có thể ảnh hưởng tính sẵn sàng của toàn dịch vụ.

~~~mermaid
flowchart TD
    A["Xác định primary/backup và năng lực C"] --> B["Sao lưu / review cấu hình"]
    B --> C["Đánh dấu A down hoặc thêm C backup"]
    C --> D["nginx -t"]
    D --> E{"Cấu hình hợp lệ?"}
    E -->|"Không"| F["Sửa cấu hình"]
    F --> D
    E -->|"Có"| G["Reload đúng instance"]
    G --> H["curl nhiều request + kiểm tra upstream logs"]
    H --> I{"Backend được chọn đúng?"}
    I -->|"Không"| J["Khôi phục cấu hình trước và kiểm tra lỗi"]
    I -->|"Có"| K["Theo dõi 5xx, latency, tải và session"]
~~~

**Checklist trước khi thao tác:**

1. Đọc trạng thái ứng dụng A/B/C, phân biệt “server thật sự lỗi” với “server được `down` theo kế hoạch”.
2. Xác định primary nào còn phục vụ sau thay đổi; tính lại công suất dự kiến.
3. Kiểm tra C có cùng contract HTTP, dữ liệu, secrets và khả năng truy cập dependency không.
4. Xác định upstream group thực sự được `proxy_pass` tham chiếu và thuật toán đang dùng.
5. Kiểm tra chính sách retries, đặc biệt với phương thức ghi hoặc response streaming.
6. Chạy `nginx -t` rồi reload theo môi trường phù hợp.
7. Gửi request với đúng `Host`/SNI và URI; log phải xác nhận `$upstream_addr` đúng.
8. Giám sát response 5xx, kết nối đang mở, thời gian backend, session và sức khỏe từng node.
9. Có cách quay lại cấu hình đã kiểm chứng và khả năng phục hồi ứng dụng/data khi lỗi.

**Đừng chỉ ping backend C rồi tuyên bố failover sẵn sàng.** Cần kiểm thử theo đường thật: client → Nginx virtual host → upstream selection → C → dữ liệu/backend dependencies.

## 17. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Trong upstream có A/B là primary và C có `backup`. A/B khỏe. C có nhận một phần request round robin hằng ngày không?

**Câu 2.** Khi đánh dấu A `down` nhưng B vẫn khỏe, request mới thường đi tới B hay C?

**Câu 3.** Khi cả A và B `down`, C vẫn là `backup` và khỏe, C đóng vai trò gì?

**Câu 4.** `down` có gửi lệnh stop tiến trình ứng dụng hoặc chặn kết nối trực tiếp tới backend đó không?

**Câu 5.** Vì sao một primary trả HTTP 404 không đồng nghĩa Nginx nên tự dùng server backup?

**Câu 6.** `max_fails=2 fail_timeout=15s` có tạo active health check ping backend mỗi 15 giây không?

**Câu 7.** `proxy_next_upstream error timeout http_502 http_503;` tác động ra sao tới việc retry/thống kê thất bại?

**Câu 8.** Vì sao `weight=1` không thay cho `backup` nếu mục tiêu là standby thuần túy?

**Câu 9.** Khi dùng `ip_hash`, tại sao `down` đôi khi hữu ích hơn xóa một server khỏi file?

**Câu 10.** Bạn muốn thêm `backup` vào một upstream đang dùng `ip_hash`. Cần làm gì trước khi deploy?

**Câu 11.** Sau reload cấu hình đánh dấu A `down`, người dùng vẫn thấy request streaming trên A. Có nhất thiết nghĩa là Nginx chọn sai A cho request mới không?

**Câu 12.** Nginx trả HTTP 200 khi mọi primary đã `down`. Điều gì cần kiểm tra để kết luận backup thực sự phục vụ?

**Câu 13.** Khi API POST đã ghi dữ liệu ở A nhưng kết nối mất trước response, retry sang C có nguy cơ gì?

**Câu 14.** Trong lab với A=18181, B=18182, C=18183, log `upstream=127.0.0.1:18183` cho biết gì?

**Câu 15.** Vì sao server C luôn “healthy” theo TCP nhưng vẫn không phải backup đáng tin cậy về mặt nghiệp vụ?

### Đáp án tham khảo

1. **Không.** `backup` không tham gia chia tải thông thường khi còn primary khả dụng.
2. B vẫn là primary; C chưa cần nhận request.
3. C trở thành lựa chọn dự phòng khi không còn primary được chọn.
4. **Không.** `down` chỉ loại entry khỏi lựa chọn upstream trong cấu hình đó; backend vẫn có thể chạy độc lập.
5. 404 có thể là tài nguyên không tồn tại, không phải server không khả dụng; retry/failure semantics được quy định riêng.
6. **Không.** Đây là ngưỡng passive failure và khoảng thời gian đánh giá/không khả dụng; không tự tạo active probe.
7. Nginx có thể retry theo các điều kiện được liệt kê khi vẫn còn cơ hội, và một số điều kiện được tính là lần thử không thành công để quản lý passive failure.
8. `weight=1` vẫn cho phép server nhận traffic thông thường; `backup` giữ vai trò standby.
9. Giữ entry trong cấu trúc hash có thể giảm xáo trộn ánh xạ client khi tạm loại node.
10. Kiểm tra giới hạn tương thích của `backup` với `ip_hash`, chọn thiết kế HA/session phù hợp, chạy `nginx -t` và test hành vi.
11. Không nhất thiết. Kết nối đang mở từ trước có thể còn tồn tại trong giai đoạn graceful shutdown/drain.
12. Quan sát `$upstream_addr` và `$upstream_cache_status`, hoặc backend-specific marker; 200 có thể từ cache hay một handler khác.
13. Có thể tạo tác dụng phụ lặp hoặc dữ liệu trùng; cần idempotency/retry policy có kiểm soát.
14. Nginx đã liên hệ backend C (cổng 18183) trong request được log; đối chiếu status và body để xác nhận kết quả.
15. Vì còn yêu cầu dữ liệu đồng bộ, schema, secrets, dependency, công suất và khả năng thực hiện nghiệp vụ.

**Kết luận:** `backup` định nghĩa **server dự phòng khi không còn primary khả dụng**; `down` định nghĩa **server không được chọn theo cấu hình tại thời điểm đó**. Hai tham số hỗ trợ vận hành an toàn khi bảo trì và mất backend, nhưng không tự đảm bảo health checks chủ động, nhất quán dữ liệu, đủ công suất hay chuyển tiếp các kết nối dài không gián đoạn. Hãy luôn kiểm chứng trạng thái upstream thực bằng request và log, kết hợp `max_fails`, `fail_timeout`, `proxy_next_upstream` và quy trình reload/rollback có kiểm soát.
