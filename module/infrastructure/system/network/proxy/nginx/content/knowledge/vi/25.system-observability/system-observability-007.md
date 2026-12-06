# Phát hiện mất cân bằng lưu lượng giữa các upstream

## 1. Mất cân bằng upstream là gì?

Nginx có thể phân phối request tới nhiều backend trong một nhóm upstream. Khi các backend có năng lực tương đương và chính sách cân bằng tải là round robin với trọng số bằng nhau, lưu lượng thường được chia tương đối đồng đều trong một khoảng quan sát đủ dài. Tuy nhiên, thực tế có thể xuất hiện một backend nhận quá nhiều request, một backend gần như không nhận traffic, hoặc số request tương đương nhưng một node lại chịu phần lớn thời gian xử lý và dữ liệu.

Một số dấu hiệu thường gặp:

- Một upstream server nhận tỷ lệ request cao bất thường so với trọng số cấu hình.
- Một node có request count thấp nhưng số kết nối đang mở hoặc thời gian xử lý rất cao.
- Một backend có latency p95/p99, timeout hoặc 5xx cao hơn các node còn lại.
- Request liên tục được retry từ backend lỗi sang backend khác, làm số lần attempt lệch khỏi số request ban đầu.
- Một node nhận nhiều kết nối WebSocket/gRPC kéo dài nên giữ tài nguyên lâu hơn các node chỉ xử lý request ngắn.
- Một backend không nhận request dù đang được khai báo trong upstream group.

Không thể kết luận mất cân bằng chỉ từ một con số. Cần so sánh **request count, attempt count, bytes, latency, error rate và active connections** với thuật toán cân bằng tải, weight, trạng thái health và đặc điểm workload.

```mermaid
flowchart TD
    A["Thu thập access log và metric backend"]
    B["Nhóm theo upstream server"]
    C["So sánh request / attempt / bytes / latency"]
    D{"Có lệch khỏi phân phối kỳ vọng?"}
    E["Kiểm tra weight và thuật toán"]
    F["Kiểm tra retry, sticky session, health"]
    G["Đối chiếu CPU, queue, connection và network"]
    H["Điều chỉnh có kiểm soát rồi đo lại"]
    I["Lưu baseline và tiếp tục giám sát"]
    A --> B --> C --> D
    D -->|Không| I
    D -->|Có| E --> F --> G --> H --> I
```

Bài thuộc chương **Quan sát hệ thống** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Đọc các biến upstream trong access log để xác định backend được chọn.
- Đo phân phối request và attempt, so sánh với weight và thuật toán đang dùng.
- Nhận biết ảnh hưởng của retry, sticky session, health check và kết nối kéo dài.
- Kết hợp log Nginx với metric CPU, latency, connection và queue của backend.
- Phân biệt metric toàn cục của stub_status với metric chi tiết theo upstream.
- Xây dựng quy trình điều tra và kiểm chứng sau khi thay đổi cấu hình.

## 2. Hiểu chính sách cân bằng tải trước khi đánh giá

Phân phối đều không phải lúc nào cũng là mục tiêu. Trước khi đo, hãy đọc cấu hình upstream và xác định thuật toán đang áp dụng.

### Round robin mặc định và weight

Nếu không khai báo thuật toán khác, Nginx dùng weighted round robin. Với các server có trọng số bằng nhau, số request thường tiến gần nhau trong khoảng đủ dài. Nếu khai báo weight, tỷ lệ kỳ vọng được tính theo tổng trọng số.

Ví dụ:

```nginx
upstream api_backend {
    server 10.0.1.11:8080 weight=5;
    server 10.0.1.12:8080 weight=3;
    server 10.0.1.13:8080 weight=2;
}
```

Tổng weight là 10, vì vậy tỷ lệ request kỳ vọng gần đúng:

| Backend | Weight | Tỷ lệ request kỳ vọng |
| --- | ---: | ---: |
| 10.0.1.11:8080 | 5 | 50% |
| 10.0.1.12:8080 | 3 | 30% |
| 10.0.1.13:8080 | 2 | 20% |

Nếu log cho thấy tỷ lệ 49%, 31%, 20% trong một cửa sổ đủ dài thì đây có thể là phân phối đúng. Không nên cảnh báo chỉ vì ba node không nhận đúng một phần ba traffic.

### least_conn

```nginx
upstream api_backend {
    least_conn;

    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
    server 10.0.1.13:8080;
}
```

least_conn chọn server có ít kết nối đang hoạt động nhất, có xét weight nếu các server được đặt trọng số khác nhau. Số request tích lũy có thể lệch nhau mà vẫn đúng chính sách, vì request mới được đưa tới node đang có ít connection hơn tại thời điểm lựa chọn.

Thuật toán này hữu ích khi thời gian sống của kết nối khác nhau đáng kể, nhưng không đo trực tiếp CPU, độ phức tạp của truy vấn hoặc dung lượng dữ liệu.

### ip_hash và hash

ip_hash giữ các client có cùng địa chỉ IP ở cùng một server trong điều kiện nhóm server không thay đổi. Một số client lớn sau NAT có thể tạo tải lệch. Khi server thay đổi trạng thái, mapping có thể thay đổi.

Với hash, Nginx chọn server dựa trên một key do cấu hình cung cấp:

```nginx
upstream cache_backend {
    hash $request_uri consistent;

    server 10.0.2.11:8080;
    server 10.0.2.12:8080;
    server 10.0.2.13:8080;
}
```

Nếu key có ít giá trị hoặc một vài key rất phổ biến, phân phối request có thể lệch dù thuật toán hoạt động đúng. Consistent hashing giảm số key bị remap khi membership thay đổi, nhưng không bảo đảm workload đồng đều.

### random và các biến thể

Nginx hỗ trợ random và tùy chọn two least_conn để chọn ngẫu nhiên trong một nhóm ứng viên rồi so sánh số kết nối. Khi điều tra, ghi rõ thuật toán, weight và key đang sử dụng; đừng áp dụng tiêu chuẩn 50/50 cho một nhóm đang dùng ip_hash hoặc hash theo URI.

## 3. Xác định upstream server từ access log

Biến quan trọng nhất để biết request đã được chuyển tới backend nào là $upstream_addr. Kết hợp với các biến trạng thái và thời gian:

| Biến | Ý nghĩa |
| --- | --- |
| $upstream_addr | Địa chỉ server upstream đã được thử |
| $upstream_status | Status nhận từ từng lần thử upstream |
| $upstream_connect_time | Thời gian thiết lập kết nối upstream |
| $upstream_header_time | Thời gian tới khi nhận header response upstream |
| $upstream_response_time | Tổng thời gian response từ upstream |
| $upstream_bytes_sent | Số byte Nginx gửi tới upstream |
| $upstream_bytes_received | Số byte Nginx nhận từ upstream |
| $upstream_cache_status | Trạng thái cache upstream như HIT, MISS, BYPASS hoặc EXPIRED |
| $request_time | Tổng thời gian xử lý request tại Nginx, từ lúc đọc byte đầu tiên client tới khi ghi log sau response |
| $status | Status cuối cùng Nginx trả về client |
| $proxy_host | Tên/địa chỉ host upstream mà proxy_pass sử dụng |

Các biến này thuộc HTTP upstream module. Với request không đi qua upstream, một số trường có thể rỗng hoặc mang giá trị đặc biệt.

### Log JSON theo từng request

Khai báo log_format trong http context:

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"upstream_group":"$proxy_host",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"connect_time":"$upstream_connect_time",'
          '"header_time":"$upstream_header_time",'
          '"response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received",'
          '"cache_status":"$upstream_cache_status",'
          '"request_time":"$request_time",'
          '"status":$status,'
          '"method":"$request_method",'
          '"uri":"$uri"'
        '}';

    server {
        access_log /var/log/nginx/upstream-access.json upstream_json;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

escape=json giúp escape ký tự đặc biệt trong biến để tạo JSON hợp lệ; tính năng này có từ Nginx 1.11.8. $upstream_bytes_received có từ 1.11.4 và $upstream_bytes_sent có từ 1.15.8. Kiểm tra version và module trước khi dùng ở bản cũ. Chỉ log $uri thay vì toàn bộ $request_uri nếu query string có thể chứa token hoặc dữ liệu nhạy cảm. Không ghi Authorization, cookie hoặc secret vào log.

$proxy_host thường giúp nhận diện tên nhóm được dùng trong proxy_pass; $upstream_addr cho biết peer thực tế. Nếu dùng nhiều upstream group, internal redirect hoặc dynamic upstream, hãy giữ cả hai để phân biệt tên logical với địa chỉ backend.

Nếu website dùng proxy cache, ghi thêm $upstream_cache_status để phân biệt request HIT được phục vụ từ cache với request MISS/BYPASS phải truy cập upstream. Với cache HIT, $upstream_addr có thể rỗng vì không có backend nào được gọi cho request đó. Khi tính phân phối tải backend, hãy đếm các request thực sự đi tới upstream và phân loại cache status; nếu gộp mọi request client vào mẫu số, tỷ lệ sẽ bị sai.

## 4. Một request có thể tạo nhiều upstream attempts

Khi Nginx thử backend rồi retry sang server khác, một dòng access log có thể chứa nhiều giá trị trong $upstream_addr, $upstream_status và các biến thời gian. Các lần thử trong cùng nhóm thường được phân tách bằng dấu phẩy; các nhóm upstream khác nhau qua internal redirect có thể được phân tách bằng dấu hai chấm.

Ví dụ minh họa:

```text
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="502, 200"
upstream_response_time="0.010, 0.083"
```

Request ban đầu được thử ở 10.0.1.11:8080, nhận 502, sau đó retry sang 10.0.1.12:8080 và thành công. Nếu chỉ đếm tất cả địa chỉ xuất hiện trong log, backend thứ hai được tính một attempt nhưng không nhất thiết là backend được chọn đầu tiên.

Nên xây dựng hai loại số liệu riêng:

- **Request distribution:** đếm backend được chọn ở lần thử đầu tiên cho mỗi request, để đánh giá thuật toán phân phối request.
- **Attempt distribution:** đếm mọi lần thử, để thấy tải phát sinh do retry và backend thường xuyên lỗi.

Không đếm một dòng access log thành một attempt duy nhất nếu $upstream_addr có nhiều peer. Đồng thời không đếm các peer retry như nhiều request client độc lập.

Các giá trị upstream được ghi theo thứ tự lần thử tương ứng; khi phân tích, phải giữ quan hệ giữa $upstream_addr, $upstream_status và các biến thời gian. Parser cần hiểu cả dấu phẩy và dấu hai chấm, thay vì tách chuỗi tùy tiện.

## 5. Đo tỷ lệ phân phối và so sánh với weight

Với weighted round robin, tỷ lệ kỳ vọng của server i là:

\[
p_i = \frac{w_i}{\sum_j w_j}
\]

Trong đó w_i là weight của server i. Nếu có 10.000 request và weight 5:3:2, số request kỳ vọng xấp xỉ 5.000, 3.000 và 2.000.

Tỷ lệ quan sát:

\[
observed_i = \frac{requests_i}{\sum_j requests_j}
\]

Độ lệch tuyệt đối:

\[
deviation_i = observed_i - p_i
\]

Ví dụ:

| Backend | Expected | Observed | Deviation |
| --- | ---: | ---: | ---: |
| A (weight 5) | 50% | 49% | -1 điểm % |
| B (weight 3) | 30% | 38% | +8 điểm % |
| C (weight 2) | 20% | 13% | -7 điểm % |

Backend B đang nhận tỷ trọng cao hơn cấu hình kỳ vọng, trong khi C nhận ít hơn. Đây là tín hiệu cần điều tra, chưa phải bằng chứng Nginx chọn sai server: cần kiểm tra số mẫu, retry, health state, sticky policy và cách log được tổng hợp.

### Chọn cửa sổ thời gian đủ dài

- Không kết luận từ vài request đầu sau reload.
- So sánh cùng khung thời gian giữa các backend.
- Tách traffic giờ cao điểm, thấp điểm và đợt deploy.
- Dùng cửa sổ trượt 5 phút/15 phút và baseline theo giờ/ngày.
- Đặt ngưỡng cảnh báo theo workload thực tế, không dùng một ngưỡng cứng cho mọi dịch vụ.

Với weighted round robin, phân phối trên tập request stateless lớn thường tiến gần tỷ lệ weight. Với least_conn, ip_hash và hash, request count có thể không tiến gần weight ratio vì thuật toán tối ưu theo trạng thái kết nối hoặc key.

## 6. Request count không đồng nghĩa với tải backend

Hai backend có thể nhận cùng số request nhưng tải xử lý khác xa nhau. Ví dụ, một request tìm kiếm mất 2 giây và trả 10 MB, trong khi một request health check mất 2 ms và trả vài byte.

Nên đo song song:

| Nhóm metric | Câu hỏi cần trả lời |
| --- | --- |
| Request count | Backend nhận bao nhiêu request? |
| Attempt count | Nginx đã thử bao nhiêu lần tới backend? |
| Request/response bytes | Backend gửi/nhận bao nhiêu dữ liệu? |
| Connect time | Có vấn đề mở kết nối tới backend không? |
| Header time | Backend mất bao lâu để bắt đầu trả response? |
| Response time | Backend mất bao lâu để hoàn tất response? |
| Active connections | Có nhiều phiên đang giữ kết nối không? |
| CPU/memory | Node có bị bão hòa tài nguyên không? |
| Queue/thread pool | Request có đang xếp hàng trong backend không? |
| Error/timeout rate | Node nào thường xuyên lỗi hoặc bị retry? |

$upstream_response_time là thời gian Nginx đo cho upstream attempt, không phải thời gian CPU thuần của ứng dụng. Nó có thể bao gồm thời gian backend xử lý và truyền response. Đối chiếu với metric nội bộ của ứng dụng để xác định nguyên nhân.

Một node có request count thấp nhưng response time và active connections cao vẫn có thể là node quá tải, đặc biệt với streaming, download lớn, WebSocket hoặc gRPC stream kéo dài.

## 7. Ảnh hưởng của retry và passive health checks

Nginx có thể thử một upstream peer khác nếu request gặp điều kiện được khai báo trong proxy_next_upstream và còn peer phù hợp. Ví dụ:

```nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 3;
    proxy_next_upstream_timeout 5s;

    proxy_pass http://api_backend;
}
```

Một node lỗi có thể có request count lần đầu cao nhưng response cuối cùng lại được phục vụ bởi node khác. Ngược lại, node khỏe có thể nhận thêm attempts do retry. Phân tích cả $upstream_addr và $upstream_status để nhận ra pattern này.

Không bật retry một cách máy móc cho mọi request. Với request không idempotent, retry có thể tạo hành động trùng lặp nếu ứng dụng đã xử lý request trước khi kết nối bị đứt. Nginx có các quy tắc bảo vệ cho non-idempotent request; hãy hiểu semantics của ứng dụng và cấu hình proxy_next_upstream trước khi thay đổi.

### max_fails và fail_timeout

Có thể cấu hình passive health check trong upstream:

```nginx
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.13:8080 max_fails=3 fail_timeout=10s;
}
```

max_fails là số lần thử thất bại trong khoảng fail_timeout trước khi Nginx tạm coi server không khả dụng; fail_timeout cũng xác định khoảng thời gian server bị coi là không khả dụng. Các điều kiện được tính phụ thuộc cấu hình và loại lỗi upstream. Nếu upstream group chỉ có một server, max_fails và fail_timeout không có tác dụng loại server đó khỏi nhóm.

Đây là passive health check: Nginx phát hiện lỗi thông qua request thật. Nó không gửi probe chủ động định kỳ tới mọi server. Active health check dùng directive health_check thuộc NGINX Plus; đừng nhầm tính năng này với passive failure handling trong bản open source.

NGINX Plus còn có tham số slow_start để tăng dần tỷ lệ traffic gửi tới một peer vừa khôi phục hoặc mới gia nhập nhóm. slow_start không có trong NGINX Open Source; nếu dùng bản OSS, hãy kiểm soát quá trình đưa node trở lại pool bằng quy trình vận hành hoặc cơ chế điều phối bên ngoài.

## 8. Sticky sessions và kết nối kéo dài

Một số thuật toán cố ý giữ một nhóm client hoặc key trên cùng backend:

- ip_hash có thể gom nhiều người dùng sau cùng NAT vào một node.
- hash $request_uri có thể đưa URI phổ biến về cùng server.
- Cookie affinity ở layer phía trước có thể duy trì session.
- WebSocket/gRPC stream giữ connection lâu nên node đang có ít request mới vẫn giữ nhiều tài nguyên.
- HTTP keepalive làm giảm chi phí tạo TCP connection, nhưng không phải bằng chứng request được phân phối đều.

Với least_conn, Nginx chọn peer có ít active connections hơn, không phải peer có CPU rảnh nhất. Nếu backend A đang giữ nhiều WebSocket, backend B có thể nhận thêm request ngắn; số request tích lũy giữa hai node sẽ khác nhau nhưng đây có thể là hành vi mong muốn.

Khi đánh giá mất cân bằng, ghi nhận thuật toán affinity, NAT, key cardinality, session lifetime và loại giao thức. Đừng loại bỏ sticky session chỉ để làm biểu đồ request count đẹp hơn nếu ứng dụng cần session affinity.

## 9. Kiểm tra trạng thái upstream và giới hạn của stub_status

Module ngx_http_stub_status_module cung cấp số liệu tổng quan về hoạt động HTTP của Nginx, ví dụ:

- Active connections.
- Accepted và handled connections.
- Tổng số requests.
- Reading, Writing và Waiting connections.

Ví dụ endpoint status nội bộ:

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

stub_status hữu ích để xem Nginx có đang tăng connection/request bất thường hay không. Tuy nhiên, nó **không** cung cấp phân phối request hoặc active connection riêng cho từng upstream server trong bản open source. Không thể dùng riêng trang này để kết luận backend A đang nhận bao nhiêu traffic so với backend B.

Với NGINX Open Source, có thể xây metric theo upstream từ access log bằng log collector/agent hoặc module quan sát phù hợp. nginx-prometheus-exporter dựa trên stub_status cung cấp metric tổng quan Nginx; nó không tự tạo metric per-upstream từ stub_status.

NGINX Plus cung cấp API động để quan sát trạng thái upstream server, gồm số liệu theo peer như request/connection/failure tùy phiên bản API. Active health checks và API cần giấy phép/phiên bản phù hợp. Nếu dùng bên thứ ba như VTS hoặc exporter đọc log, cần đánh giá khả năng tương thích, bảo trì, bảo mật endpoint và độ trễ metric.

Không mở endpoint status/API ra Internet. Giới hạn bằng loopback, mạng quản trị, authentication và firewall phù hợp.

## 10. Xây dashboard và cảnh báo phát hiện lệch tải

Một dashboard hữu ích nên có cùng trục thời gian và một series cho mỗi backend:

1. Request count và request rate theo upstream address.
2. Tỷ lệ request so với weight kỳ vọng (chỉ áp dụng khi thuật toán phù hợp).
3. Attempt count và tỷ lệ retry.
4. p50/p95/p99 upstream response time và connect time.
5. 5xx/timeout rate theo backend.
6. Bytes sent/received và active connections.
7. CPU, memory, queue, thread pool và network của từng backend.

Nếu upstream dùng hostname động, container hoặc IP thay đổi sau mỗi lần deploy, hãy chuẩn hóa `$upstream_addr` sang instance/service label bằng inventory hoặc service discovery tại thời điểm ghi log. Tránh gộp mọi địa chỉ mới vào một nhãn `unknown`, vì điều đó che mất node cụ thể đang lệch tải.

Ví dụ bảng theo cửa sổ 5 phút:

| Backend | Request rate | Expected share | p95 response | 5xx rate | Active conn |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 480 req/s | 50% | 85 ms | 0.1% | 120 |
| B | 760 req/s | 30% | 420 ms | 4.2% | 510 |
| C | 190 req/s | 20% | 70 ms | 0.0% | 55 |

Bảng này cho thấy B vừa nhận traffic cao hơn tỷ trọng dự kiến vừa có latency, lỗi và connection cao. Cần kiểm tra retry hoặc sticky key trước khi kết luận thuật toán round robin bị lỗi.

### Gợi ý cảnh báo

- Request share lệch khỏi expected share quá ngưỡng trong nhiều cửa sổ liên tiếp.
- Một backend không có request trong khi các peer khác đang nhận traffic.
- p95/p99 response time của một peer cao hơn baseline hoặc các peer cùng nhóm.
- 5xx, timeout hoặc retry rate của một peer tăng đột biến.
- Active connection hoặc queue của một backend tăng trong khi các node khác còn rảnh.
- Tổng request rate tăng nhanh nhưng một upstream peer không tăng tương ứng.

Dùng ngưỡng có thời gian duy trì và yêu cầu số mẫu tối thiểu để tránh cảnh báo do traffic thấp hoặc một đợt deploy ngắn. Với least_conn, hash hoặc sticky sessions, cảnh báo nên dựa thêm vào latency, active connections và backend saturation thay vì chỉ so request share.

## 11. Lab: đo phân phối weighted round robin

Lab này dùng ba backend có weight 5:3:2. Mục tiêu là tạo đủ request, ghi $upstream_addr và so sánh tỷ lệ quan sát với tỷ lệ kỳ vọng.

### Bước 1 — chuẩn bị ba backend

Dùng ba service HTTP thử nghiệm trên các cổng riêng, ví dụ:

- Backend A: 127.0.0.1:9101
- Backend B: 127.0.0.1:9102
- Backend C: 127.0.0.1:9103

Mỗi backend trả cùng response đơn giản và có thể thêm header định danh X-Backend: A/B/C để xác nhận server đã xử lý request. Chạy trong staging hoặc máy lab, không dùng backend production.

### Bước 2 — khai báo upstream và log

```nginx
http {
    upstream weighted_api {
        zone weighted_api 64k;

        server 127.0.0.1:9101 weight=5;
        server 127.0.0.1:9102 weight=3;
        server 127.0.0.1:9103 weight=2;
    }

    log_format weighted_audit
        '$time_iso8601 "$request_method $uri" '
        'upstream=$upstream_addr status=$upstream_status '
        'connect=$upstream_connect_time '
        'response=$upstream_response_time';

    server {
        listen 127.0.0.1:8090;
        server_name weighted-lab;

        access_log /tmp/nginx-weighted-audit.log weighted_audit;

        location / {
            proxy_pass http://weighted_api;
        }
    }
}
```

Nếu file cấu hình chính đã có http {}, chỉ thêm upstream, log_format và server vào context hiện tại; không tạo khối http thứ hai. zone chia sẻ trạng thái upstream giữa các worker; nó đặc biệt quan trọng khi muốn trạng thái và giới hạn connection được quản lý chung.

### Bước 3 — kiểm tra và gửi tải

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx

for i in $(seq 1 10000); do
    curl -s http://127.0.0.1:8090/test >/dev/null
done
```

Dùng một client tuần tự để quan sát phân phối cơ bản. Sau đó có thể tăng concurrency ở môi trường lab để so sánh ảnh hưởng của tải đồng thời. Không chạy benchmark lớn trên máy đang phục vụ traffic thật.

### Bước 4 — tổng hợp theo upstream

Đọc /tmp/nginx-weighted-audit.log, nhóm theo địa chỉ backend trong trường upstream, đếm request không retry và tính tỷ lệ:

```text
A: 4,990 requests -> 49.9%
B: 3,010 requests -> 30.1%
C: 2,000 requests -> 20.0%
```

Kết quả này gần với tỷ lệ kỳ vọng 50/30/20. Nếu log có nhiều địa chỉ trong một dòng, phân loại riêng lần thử đầu và toàn bộ attempts; không tính retry thành request độc lập khi đánh giá request distribution.

### Bước 5 — tạo tình huống bất thường và so sánh

Trong lab, thay weight hoặc tạm dừng một backend để quan sát:
- Khi weight đổi, tỷ lệ kỳ vọng cũng đổi.
- Khi backend lỗi, retry/passive health có thể làm attempt distribution khác request distribution.
- Khi dùng ip_hash, nhiều request từ cùng một client sẽ bám vào một node.
- Khi dùng least_conn, số request có thể không chia theo tỷ lệ weight vì connection lifetime khác nhau.

Ghi lại cấu hình, thời điểm thay đổi và log tương ứng. Khôi phục cấu hình lab sau khi thử.

### Bước 6 — hoàn nguyên

Xóa upstream/server block và backend thử nghiệm nếu không còn cần, kiểm tra nginx -t, reload và xác nhận endpoint lab không còn được expose. Giữ lại số liệu mẫu trong báo cáo lab nếu cần so sánh.

## 12. Quy trình chẩn đoán mất cân bằng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Một backend nhận nhiều request hơn trong round robin | Weight khác nhau, retry hoặc log đếm attempt | Đọc upstream config; phân biệt first attempt với tất cả attempts |
| Backend A nhận ít request nhưng nhiều active connections | Kết nối dài, WebSocket/gRPC hoặc request chậm | Đối chiếu active connections, session lifetime và response time |
| Một backend không nhận request | Server down, bị đánh dấu unavailable, DNS/resolve lỗi hoặc config chưa reload | Kiểm tra upstream config, error log, DNS và trạng thái health |
| Request count lệch theo IP | ip_hash, NAT hoặc sticky session | Kiểm tra thuật toán và phân bố client IP |
| Một vài URI dồn vào một node | Hash key có cardinality thấp hoặc hot key | Kiểm tra hash key và request URI phổ biến |
| Attempt count của node lỗi tăng | proxy_next_upstream retry hoặc backend timeout | Đọc $upstream_addr, $upstream_status và retry policy |
| Tất cả node đều chậm nhưng request share cân bằng | Backend pool quá tải tổng thể hoặc dependency chung chậm | Đối chiếu CPU, queue, DB, network và p95/p99 |
| stub_status bình thường nhưng backend lệch | stub_status không có metric per-upstream | Thu thập upstream access log hoặc dùng NGINX Plus API/agent phù hợp |
| Log có nhiều giá trị upstream trong một dòng | Một request có nhiều lần thử hoặc internal redirect | Parse delimiter và giữ thứ tự các biến upstream |
| Một backend có 5xx cao hơn peer khác | Node lỗi, cấu hình khác biệt hoặc dependency cục bộ | So sánh error log, version, config và health của từng node |
| Weight thay đổi nhưng phân phối chưa đổi | Chưa reload, request volume thấp hoặc sticky/hash policy | Kiểm tra nginx -T, reload thành công và thuật toán đang áp dụng |
| Backend mới nhận rất ít traffic ngay sau deploy | Health state, weight thấp hoặc slow_start trong NGINX Plus | Kiểm tra tham số upstream, edition đang dùng và thời điểm node gia nhập pool |

### Trình tự điều tra

1. Chụp lại cấu hình upstream đã nạp bằng nginx -T.
2. Xác định thuật toán, weight, server state, max_fails, fail_timeout, retry và sticky policy.
3. Lấy log theo cùng một cửa sổ thời gian, nhóm $upstream_addr.
4. Tính request distribution theo lần thử đầu; tính attempt distribution riêng.
5. So sánh với tỷ lệ weight chỉ khi dùng thuật toán phù hợp.
6. Đối chiếu response/connect time, bytes, 5xx, active connection và metric backend.
7. Kiểm tra health check, NAT, hash key, kết nối kéo dài và retry.
8. Thay đổi một tham số tại một thời điểm, reload sau nginx -t, rồi đo lại cùng cửa sổ.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Ba server có weight 5:3:2 thì tỷ lệ request kỳ vọng theo weighted round robin là bao nhiêu?

*Gợi ý:* 50%, 30%, 20% vì tổng weight bằng 10.

**Bài 2.** Vì sao không nên mong request count bằng nhau khi dùng least_conn?

*Gợi ý:* Thuật toán chọn server có ít active connections hơn, nên request count phụ thuộc thời gian sống của connection.

**Bài 3.** $upstream_addr có nhiều địa chỉ trong cùng một dòng nghĩa là gì?

*Gợi ý:* Một request có thể đã thử nhiều peer do retry hoặc qua nhiều upstream group/internal redirect.

**Bài 4.** Phân biệt request distribution và attempt distribution.

*Gợi ý:* Request distribution đếm peer ở lần thử đầu cho mỗi request; attempt distribution đếm mọi lần thử kể cả retry.

**Bài 5.** Vì sao một backend nhận ít request nhưng vẫn quá tải?

*Gợi ý:* Request có thể nặng hoặc kéo dài, giữ nhiều connection, dùng nhiều CPU/memory hoặc tạo queue lớn.

**Bài 6.** ip_hash có thể gây lệch tải như thế nào?

*Gợi ý:* Client cùng IP được ghim vào cùng node; nhiều người dùng sau NAT có thể dồn vào một peer.

**Bài 7.** $upstream_response_time có phải CPU time của ứng dụng không?

*Gợi ý:* Không. Nó đo thời gian upstream response tại Nginx, bao gồm xử lý và truyền response.

**Bài 8.** stub_status có cho biết request count theo từng upstream server không?

*Gợi ý:* Không. Nó cung cấp metric tổng quan của Nginx; cần log/agent/API phù hợp để có số liệu per-upstream.

**Bài 9.** max_fails và fail_timeout thuộc passive hay active health check?

*Gợi ý:* Passive health check, dựa trên lỗi phát sinh từ request thật.

**Bài 10.** Vì sao cần kiểm tra retry trước khi kết luận backend được chọn quá nhiều?

*Gợi ý:* Một request có thể tạo nhiều attempts và làm lệch số đếm nếu parser tính mỗi địa chỉ như một request độc lập.

**Bài 11.** Backend A có p95 cao và active connections cao nhưng request rate thấp. Nên kiểm tra gì?

*Gợi ý:* Connection lifetime, WebSocket/gRPC, request nặng, queue và dependency; đừng chỉ tăng weight hoặc chuyển thuật toán.

**Bài 12.** Sau khi đổi weight, cần xác minh những gì?

*Gợi ý:* nginx -t, cấu hình thực tế bằng nginx -T, reload thành công và phân phối trong một cửa sổ đủ mẫu.

## 14. Checklist triển khai và kết luận

- [ ] Ghi lại thuật toán cân bằng tải và weight của từng upstream server.
- [ ] Bật access log có $upstream_addr, $upstream_status và thời gian upstream.
- [ ] Ghi $upstream_cache_status và tách cache HIT khỏi request thực sự chạm backend.
- [ ] Phân biệt request count với attempt count khi có retry.
- [ ] So sánh request share với weight kỳ vọng chỉ khi thuật toán hỗ trợ cách so sánh đó.
- [ ] Theo dõi connect time, header time, response time và bytes theo peer.
- [ ] Đối chiếu active connections, CPU, memory, queue và network của backend.
- [ ] Xem xét ip_hash, hash key, NAT, WebSocket, gRPC và session affinity.
- [ ] Kiểm tra proxy_next_upstream, max_fails, fail_timeout và health state.
- [ ] Không dùng stub_status làm metric per-upstream; chọn log collector, exporter/module hoặc NGINX Plus API phù hợp.
- [ ] Bảo vệ endpoint status/API và log khỏi truy cập trái phép.
- [ ] Dùng cửa sổ quan sát đủ dài, baseline và ngưỡng cảnh báo có số mẫu tối thiểu.
- [ ] Chạy nginx -t, reload và xác minh phân phối sau mỗi thay đổi.

**Kết luận:** Phát hiện mất cân bằng upstream cần so sánh lưu lượng quan sát với chính sách Nginx đang chạy. $upstream_addr cho biết peer được thử; các biến status, connect/header/response time và byte giúp giải thích retry cùng tải thực tế. Với weighted round robin có thể so request share với tỷ lệ weight; với least_conn, ip_hash hoặc hash cần xét active connections, affinity và key. stub_status chỉ cho metric tổng quan Nginx trong bản open source, vì vậy muốn quan sát từng upstream phải thu thập log, dùng agent/module thích hợp hoặc NGINX Plus API. Chỉ thay thuật toán hay weight sau khi đã đối chiếu log, health, retry và metric backend.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, weight, least_conn, ip_hash, hash, max_fails, fail_timeout và biến upstream.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_next_upstream và retry behavior.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format, escape=json và access_log.
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): metric kết nối/request tổng quan.
- [NGINX — ngx_http_upstream_hc_module](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): active health checks trong NGINX Plus.
- [NGINX — API module](https://nginx.org/en/docs/http/ngx_http_api_module.html): API quản lý và quan sát upstream trong NGINX Plus.
