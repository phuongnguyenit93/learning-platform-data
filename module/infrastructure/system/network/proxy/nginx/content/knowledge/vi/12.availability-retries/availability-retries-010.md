# Rút một upstream khỏi lưu lượng trước khi bảo trì

## 1. Bối cảnh: bảo trì một backend mà không làm gián đoạn dịch vụ

Trong chương **Khả dụng và thử lại** của module **NETWORK_PROXY_NGINX**, Nginx được dùng làm web server và reverse proxy trước các backend. Người vận hành cần kết hợp virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi để hệ thống duy trì khả dụng khi thay đổi cấu hình hoặc cập nhật ứng dụng.

Giả sử một dịch vụ có ba instance:

```text
                         +-------------------+
Client --> Nginx proxy --+--> api-a :9001     |
                         +--> api-b :9002     |  Cùng xử lý /api/
                         +--> api-c :9003     |
                         +-------------------+

Mục tiêu: bảo trì api-b nhưng người dùng vẫn truy cập được API.
```

Nếu dừng tiến trình `api-b` ngay lập tức, những request đang xử lý tại đó có thể bị ngắt; các request tiếp theo có thể thử kết nối tới một cổng đã đóng rồi mới được retry. Thao tác đúng không phải “tắt backend rồi hy vọng Nginx tự né”, mà là **ngừng phân phối lưu lượng mới, chờ công việc đang chạy kết thúc, rồi mới bảo trì**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đưa một peer ra khỏi vòng cân bằng tải**, **connection draining** và **dừng tiến trình**.
2. Dùng tham số `down` cho một `server` trong nhóm `upstream` HTTP và reload Nginx an toàn.
3. Xác minh bằng `$upstream_addr`, log, request thực tế và số kết nối rằng peer không còn được chọn cho lưu lượng mới.
4. Xử lý trường hợp WebSocket, gRPC, stream, download lớn hoặc request có thời gian xử lý dài.
5. Lập quy trình bảo trì cuốn chiếu nhiều backend, giữ khả năng chịu tải và có điểm rollback rõ ràng.
6. Hiểu giới hạn của `max_fails`/`fail_timeout`, `proxy_next_upstream` và tính năng quản lý peer động.

> **Phạm vi:** Bài tập trung vào Nginx HTTP proxy với `proxy_pass` và một nhóm `upstream` có nhiều peer. Tên dịch vụ, IP, cổng và đường dẫn dưới đây là dữ liệu minh họa. Không chạy trực tiếp các lệnh dừng backend của lab trên môi trường sản xuất.

## 2. Thuật ngữ: upstream group, peer, drain và shutdown

Trong Nginx, một khối `upstream` định nghĩa nhóm máy chủ đích. Mỗi dòng `server` trong nhóm thường biểu thị một **peer** mà bộ cân bằng tải có thể chọn.

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

Ở đây, `api_pool` là **upstream group**; `10.0.0.12:9000` là một **upstream server/peer**. Cụm “rút một upstream” trong thực tế thường có nghĩa **rút một peer khỏi nhóm**, không phải xóa toàn bộ định nghĩa `upstream`.

| Khái niệm | Ý nghĩa | Điều chưa được đảm bảo |
| --- | --- | --- |
| **Remove from rotation / out of service** | Không chọn peer đó cho các request mới sau khi thay đổi định tuyến có hiệu lực | Các request/kết nối cũ đã kết thúc |
| **Drain** | Ngừng nhận lưu lượng mới rồi chờ request/kết nối đang có hoàn tất theo chính sách | Mọi kết nối sẽ kết thúc trong một khoảng hữu hạn |
| **Graceful shutdown** | Ứng dụng dừng nhận công việc mới và hoàn tất công việc đang xử lý trước khi thoát | Proxy đã ngừng gửi request mới tới ứng dụng |
| **Hard stop / kill** | Dừng tiến trình hoặc máy ngay | Request đang chạy được hoàn tất |
| **Failover / retry** | Thử backend khác khi lỗi theo điều kiện cho phép | Tránh được mọi lỗi hay tránh được ghi dữ liệu trùng lặp |

**Thứ tự an toàn thông thường:**

```mermaid
flowchart LR
    A["Kiểm tra số peer khỏe và năng lực còn lại"] --> B["Ngừng chọn peer cần bảo trì"]
    B --> C["Đợi cấu hình/route hội tụ"]
    C --> D["Quan sát request và kết nối đang hoạt động"]
    D --> E["Bảo trì hoặc restart ứng dụng"]
    E --> F["Kiểm tra readiness ở peer"]
    F --> G["Đưa peer vào vòng cân bằng tải"]
    G --> H["Quan sát và hoàn tất"]
```

Từ góc nhìn Nginx, **ngừng chọn peer cho request mới** và **chờ kết nối đang có hoàn tất** là hai hành động riêng. Không nhầm việc reload cấu hình thành một nút “drain tất cả kết nối” có bảo đảm.

## 3. Phương pháp cơ bản trong Nginx Open Source: tham số down

### 3.1. Cú pháp

Tham số `down` được đặt tại directive `server` của một nhóm HTTP `upstream`:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;
    server 10.0.0.13:9000;
}
```

Ý nghĩa: khi cấu hình mới được Nginx áp dụng, `10.0.0.12:9000` được xem là không khả dụng cho việc **chọn peer trong cân bằng tải**. Các request mới sẽ được chọn trong những peer phù hợp còn lại, theo thuật toán và trạng thái thực tế.

Điều cần nhớ:

- `down` là **tham số của `server` trong `upstream`**, không phải directive độc lập trong `location`.
- Nó là **trạng thái cấu hình quản trị có chủ đích**, không cần đợi có lỗi giao tiếp.
- Nó **không tự dừng tiến trình backend**. Ứng dụng ở `10.0.0.12` có thể vẫn hoạt động, nhưng Nginx không chọn nó cho các request mới theo nhóm đã cập nhật.
- Với cách dùng bằng file cấu hình, muốn phục hồi peer phải **bỏ `down` và áp dụng lại cấu hình**.
- `down` không tự biến Nginx thành hệ thống có khả năng giải cứu các request đã gửi tới peer trước thời điểm thay đổi.
- Một peer vẫn có thể nhận traffic từ **proxy khác, đường bypass hoặc luồng cũ**; ngừng chọn trong một `upstream` không có nghĩa backend tuyệt đối không còn truy cập.

### 3.2. Ví dụ sai context

Không dùng:

```nginx
# SAI: "down" không phải directive đứng riêng trong location.
location /api/ {
    down;
    proxy_pass http://api_pool;
}
```

Và không sửa `proxy_pass` sang URL của backend khác một cách ngẫu nhiên chỉ để “né” peer, vì điều đó có thể bỏ qua cơ chế cân bằng tải, khác biệt về URI mapping, timeout hoặc header vốn đã thiết kế tại nhóm `upstream`.

### 3.3. Trường hợp chỉ còn một peer

Nếu:

```nginx
upstream api_pool {
    server 10.0.0.12:9000 down;
}
```

thì nhóm không còn peer sẵn sàng phục vụ request. Không có backend khỏe để tự chuyển sang; client có thể nhận lỗi như `502 Bad Gateway` hoặc `503 Service Unavailable` tùy tình huống Nginx/cấu hình.

Vì vậy, **trước khi rút một peer**, phải xác minh các peer còn lại đủ khỏe và đủ năng lực. Không nên thực hiện bảo trì không gián đoạn cho một hệ thống chỉ có **một instance duy nhất** mà chưa thiết kế capacity/failover.

## 4. Rút peer bằng down khác gì health check thụ động?

Trong cùng chương, `max_fails` và `fail_timeout` là tham số phục vụ **phát hiện lỗi thụ động**. Chúng và `down` giải quyết những mục đích khác nhau:

| Cơ chế | Ai quyết định / kích hoạt? | Thời gian tác động |
| --- | --- | --- |
| `server ... down` | Người vận hành hoặc hệ thống triển khai chủ động chỉ định | Cho tới khi cấu hình được thay đổi/áp lại hoặc cơ chế quản trị tương ứng cập nhật |
| `max_fails=N fail_timeout=Ts` | Nginx ghi nhận số lần giao tiếp upstream không thành công | Tạm loại khi đạt ngưỡng; hết khoảng loại có thể thử lại |
| `proxy_next_upstream` | Nginx quyết định có thể thử peer khác trong **request hiện tại** hay không | Theo lỗi, phương thức, giới hạn số lần thử và tình trạng response |
| Active health check (khi có) | Probe định kỳ hoặc hệ thống điều phối | Theo trạng thái probe và chính sách tương ứng |

Không dùng những cách sau thay cho bảo trì chủ động:

```nginx
# KHÔNG phải cơ chế drain bảo trì:
server 10.0.0.12:9000 max_fails=1 fail_timeout=30s;
```

Khi backend còn khỏe, nó không bị loại chỉ vì có tham số passive health. Muốn Nginx ngừng chọn peer trước khi bảo trì, cần **thay đổi lựa chọn upstream** bằng `down` hoặc cơ chế vận hành thích hợp.

**Thử lại cũng không phải drain.** Nếu bạn dừng backend trước rồi dựa vào `proxy_next_upstream`, request đầu tiên có thể gặp timeout; retry có thể tăng độ trễ, không khả dụng nếu response đã được gửi một phần, và có nguy cơ tạo thao tác trùng cho request có tác dụng phụ.

## 5. Tại sao reload không đồng nghĩa mọi kết nối cũ đã thoát?

Nginx thường có master process và nhiều worker. Khi reload cấu hình:

1. Master đọc và xác minh cấu hình mới.
2. Nếu việc áp dụng khả thi, tạo worker với cấu hình mới.
3. Yêu cầu worker cũ dừng nhận các kết nối mới và hoàn tất công việc đang có theo cơ chế graceful shutdown.
4. Worker cũ thoát khi phù hợp hoặc theo chính sách giới hạn thời gian shutdown.

```text
Trước reload:
  Worker cũ --request A đang chạy--> api-b
  Worker cũ --request B sắp được chọn--> api-b hoặc api-a/c

Sau reload:
  Worker mới --request mới---------> api-a hoặc api-c
  Worker cũ --request A còn chạy---> api-b (cho đến khi hoàn tất/đóng)
```

Hệ quả:

- `nginx -s reload` báo đã gửi yêu cầu reload **không phải bằng chứng đã hết kết nối tới peer cần bảo trì**.
- Request đang thực hiện, WebSocket, gRPC streaming, Server-Sent Events hoặc download lớn có thể giữ kết nối cũ khá lâu.
- Nếu Nginx có `worker_shutdown_timeout`, kết nối còn lại của worker cũ có thể bị đóng khi quá hạn; đây là **thời hạn graceful shutdown của worker**, không phải một cơ chế migration session sang backend khác.
- Các proxy/LB khác có thể vẫn tiếp tục chọn peer đó, dù Nginx instance bạn vừa reload đã rút nó.

**Không dừng ứng dụng ngay sau khi thấy lệnh reload trả exit code 0.** Cần quan sát cả luồng mới và luồng đang hoạt động.

### 5.1. Có nên đặt worker_shutdown_timeout?

`worker_shutdown_timeout` giới hạn thời gian graceful shutdown của worker khi reload/shutdown, hữu ích để tránh worker cũ tồn tại không giới hạn. Tuy nhiên, nếu đặt ngắn hơn thời gian phiên WebSocket hoặc tác vụ xử lý dài, Nginx có thể đóng kết nối khi deadline đến.

Ví dụ mang tính minh họa:

```nginx
# Nằm trong context main, không phải location.
worker_shutdown_timeout 10m;
```

Không có giá trị nào phù hợp mọi hệ thống. Hãy xác định có chấp nhận ngắt session sau thời gian chờ hay không, cách client reconnect và cách ứng dụng checkpoint/truyền lại dữ liệu. Nếu yêu cầu **zero-drop cho kết nối dài vô hạn**, một lần reload kèm timeout cưỡng bức không thể tự bảo đảm điều đó.

## 6. Quy trình bảo trì cuốn chiếu một peer: trước, trong và sau

Một playbook nên chỉ định **bằng chứng cho từng cổng kiểm tra** thay vì chỉ nêu chuỗi lệnh.

### Bước 1. Xác định đường lưu lượng và phạm vi rút

Trước khi thay đổi:

- Xác nhận đang xử lý **backend instance nào**: tên, IP/port, release, vai trò, zone/region.
- Xác định **mọi Nginx instance / gateway / ingress / load balancer** có thể gửi request tới peer đó. Nếu có hơn một proxy, phải rút ở **tất cả các bộ điều phối liên quan**, hoặc dùng cơ chế quản trị trung tâm.
- Xác minh peer còn lại **đủ số lượng và năng lực** gánh tải. Ví dụ, ba peer mỗi peer đang sử dụng ~80% tài nguyên có thể không chịu nổi khi rút một peer.
- Kiểm tra trạng thái ứng dụng, lỗi 5xx, latency p95/p99, request/connection đang chạy, cache miss và giới hạn concurrency.

Không dựa duy nhất vào “backend đáp ứng `/health`”; cần phân biệt trạng thái **readiness để nhận request mới** và **liveness của tiến trình**.

### Bước 2. Ghi nhận và sao lưu cấu hình hiện hành

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl status nginx --no-pager
```

`nginx -T` in cấu hình **trên đĩa** cùng những tệp được `include`, không phải một ảnh chụp toàn bộ trạng thái runtime. Nếu ai đó sửa file nhưng chưa reload, cấu hình trên đĩa có thể không trùng với cấu hình worker đang sử dụng. Hãy lưu **release/commit đã triển khai và xác minh** làm known-good, đồng thời có phương án quay lui.

Không in/publish cấu hình nếu chứa đường dẫn secret, khóa hoặc thông tin nhạy cảm.

### Bước 3. Đánh dấu peer cần bảo trì là down

Trước:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

Sau:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;   # bảo trì api-b
    server 10.0.0.13:9000;
}
```

`zone` là shared memory zone cho upstream group trong một Nginx instance, giúp chia sẻ trạng thái/cấu hình runtime của nhóm giữa các worker khi được hỗ trợ. Nó **không** tự đồng bộ trạng thái `down` cho các máy Nginx riêng biệt. Việc có `zone` cũng **không biến `down` trong file thành nút drain runtime**.

Nếu dùng Git/Ansible/Helm/Ingress Controller, thay đổi ở **nguồn khai báo được quản lý** thay vì chỉnh file sinh ra có thể bị ghi đè.

### Bước 4. Kiểm tra cú pháp, reload có kiểm soát

```bash
sudo nginx -t
sudo nginx -s reload
```

Hoặc dùng `sudo systemctl reload nginx` theo cách vận hành của service manager. Nên sử dụng **một quy trình nhất quán** và không gửi reload nếu `nginx -t` thất bại.

Sau reload:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/error.log
```

Điều kiện để tiếp tục: Nginx vẫn phục vụ được request, không có lỗi nạp cấu hình mới, các peer còn lại đáp ứng bình thường.

### Bước 5. Xác minh không còn lưu lượng mới vào peer được rút

Để biết request đã được gửi đến peer nào, nên ghi `$upstream_addr` và `$upstream_status`:

```nginx
# Đặt trong http { ... }:
log_format upstream_maintenance
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

# Trong server { ... }:
access_log /var/log/nginx/upstream-maintenance.log upstream_maintenance;
```

Gửi request thử đi qua **đúng virtual host và đường đi sản xuất**:

```bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health

sudo tail -n 100 /var/log/nginx/upstream-maintenance.log
```

Với request mới thực sự được xử lý bởi cấu hình sau reload, `$upstream_addr` **không nên chứa IP peer đã đặt `down`**. Nếu vẫn có giá trị `10.0.0.12:9000`, cần kiểm tra timestamp, worker cũ, request bắt đầu trước reload, location khác, Nginx instance khác hoặc một đường định tuyến bypass.

Đừng chỉ dựa vào HTTP 200: một request có thể từng thử peer hỏng rồi retry sang peer khỏe mà client chỉ thấy 200; `$upstream_addr` giúp giải thích các lần thử thực tế.

### Bước 6. Đợi request và kết nối đang hoạt động kết thúc

Sau khi xác minh không có request **mới** vào peer:

- Dùng metric từ ứng dụng/backend: số request in-flight, active connection, worker jobs đang chạy, hàng đợi, giao dịch DB.
- Kiểm tra số TCP connection tới cổng backend, nhưng phân biệt connection **idle** và request đang xử lý; không suy luận chỉ từ số socket.
- Với WebSocket, gRPC streaming hoặc SSE, có thể cần một thông báo đóng kết nối có kiểm soát để client reconnect tới peer khỏe khác.
- Với background job lấy từ queue, cần dừng **việc nhận job mới** ở chính backend/worker; việc đánh dấu HTTP upstream là `down` không tác động đến worker xử lý queue.

Ví dụ quan sát socket trên Linux nếu hệ thống có `ss`:

```bash
# Cú pháp lọc mang tính minh họa; cần chọn đúng host/port của peer.
ss -tn '( dst 10.0.0.12 and dport = :9000 )'
```

Kết quả `ss` ở **một máy** chỉ phản ánh các kết nối mà máy đó quan sát. Trong hệ thống nhiều proxy, phải xem metrics ở backend và tất cả các nguồn traffic liên quan.

**Không có quy tắc “đợi 30 giây là đủ” cho mọi workload.** Nên đặt điều kiện như “in-flight requests = 0 trong cửa sổ ổn định” và “không có session quan trọng chưa hoàn tất”, cùng một timeout tối đa đã được phê duyệt và chiến lược xử lý session còn lại.

### Bước 7. Thực hiện bảo trì

Khi các điều kiện drain đạt, đội vận hành có thể:

- Dừng ứng dụng bằng lệnh chuẩn của service manager/orchestrator.
- Thay phiên bản, cập nhật cấu hình, thực hiện migration tương thích, hoặc cập nhật hệ điều hành.
- Xác minh dữ liệu, dependency, TLS nội bộ, kết nối DB/cache và log khởi động.

Bài học không yêu cầu một lệnh `kill -9` hoặc restart cưỡng bức. **Hard stop** chỉ dùng nếu đây là phương án đã được đánh giá và chấp nhận rủi ro mất request/session.

### Bước 8. Kiểm tra readiness và đưa peer trở lại

Trước khi bỏ `down`:

1. Xác nhận tiến trình hoạt động và các cổng liên quan đã mở.
2. Gọi endpoint readiness/health **trực tiếp tới peer** qua đường nội bộ đã kiểm soát, tránh nhận response từ peer khác.
3. Kiểm tra API có ý nghĩa nghiệp vụ, dependency, tính tương thích schema và lỗi trong log.
4. Nếu backend vừa khởi động có cold cache/JIT hoặc warm-up, đánh giá năng lực trước khi nhận full traffic.

Sau đó **bỏ `down`** ở peer và reload:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000;         # hoạt động lại
    server 10.0.0.13:9000;
}
```

```bash
sudo nginx -t
sudo nginx -s reload
```

Kiểm thử lại qua Nginx; xem `$upstream_addr` có peer được đưa lại vào vòng lựa chọn, tỷ lệ lỗi, latency và tải của tất cả backend. Với thuật toán round robin, việc nhìn thấy từng peer trong vài request là tín hiệu có ích; đừng giả định chuỗi request ngắn luôn có thứ tự cố định dưới tải thực.

### Bước 9. Ghi nhận kết quả

Ghi release/config revision, thời điểm rút/đưa lại, số request in-flight khi dừng, thời lượng, lỗi/retry, kết quả smoke test và các vấn đề phát sinh. Chỉ tiếp tục bảo trì peer kế tiếp khi peer vừa đưa lại hoạt động ổn định và nhóm còn đủ khả năng chịu tải.

## 7. Chỉ đổi weight hoặc dựa vào retry có đủ không?

### 7.1. Giảm weight không đồng nghĩa drain

`weight` điều chỉnh mức ưu tiên tương đối khi phân phối request trong những thuật toán có hỗ trợ. Nếu giảm từ 5 về 1:

```nginx
upstream api_pool {
    server 10.0.0.11:9000 weight=5;
    server 10.0.0.12:9000 weight=1;
    server 10.0.0.13:9000 weight=5;
}
```

peer `api-b` vẫn **có thể được chọn** cho request mới. Giảm weight có thể giúp giảm tải trước bảo trì nhưng **không thay `down`** khi cần ngừng gửi request mới hoàn toàn.

Không dùng `weight=0` như mẹo chung để vô hiệu một peer: tùy phiên bản/module, giá trị ấy không hợp lệ hoặc không phải cơ chế quản trị được hỗ trợ. Với Nginx HTTP upstream, dùng `down` hoặc API điều phối được hỗ trợ.

### 7.2. Ngắt backend để passive health tự nhận biết có gì sai?

Nếu dừng `api-b` khi nó vẫn nằm trong vòng chọn:

- Một số request vẫn thử backend đã tắt, gặp lỗi hoặc timeout.
- Retry sang peer khác chỉ hoạt động trong những điều kiện phù hợp; request có tác dụng phụ có thể không được retry an toàn.
- Khi các peer còn lại đã quá tải, retry có thể tạo hiệu ứng **retry storm**.
- Client có thể đã nhận response headers/body; lúc đó Nginx không thể tự động chuyển phần còn lại sang peer khác theo một retry HTTP thông thường.

`max_fails`/`fail_timeout` là cơ chế phản ứng với **sự cố đã xảy ra**, không phải thủ tục rút peer có chủ đích.

### 7.3. Nếu cần thay đổi hoàn toàn không reload?

Trong triển khai dùng Nginx Open Source với upstream tĩnh trong file, `down` cần được áp dụng bằng thay đổi cấu hình và reload. Một số bản phân phối, module hoặc nền tảng điều phối có chức năng **quản lý peer động**; NGINX Plus cung cấp khả năng API/runtime và cơ chế drain riêng trong những cấu hình được hỗ trợ.

Không giả định `drain` là một tham số tĩnh phổ biến có thể sao chép nguyên vào mọi Nginx Open Source. Trong những cơ chế quản lý động, trạng thái drain có thể có nghĩa “không chọn cho request mới không gắn session, nhưng còn xử lý request đã bind/sticky đến peer”, khác với `down`. Cần dựa trên phiên bản, module, license và tài liệu của nền tảng bạn thực sự dùng.

## 8. Mô hình nhiều proxy: rút một peer ở mọi nơi

Trên thực tế, một backend thường không chỉ có một đường tới:

```mermaid
flowchart TD
    C["Clients"] --> LB["L4/L7 Load Balancer"]
    LB --> N1["Nginx edge-1"]
    LB --> N2["Nginx edge-2"]
    N1 --> A["api-a"]
    N1 --> B["api-b (bảo trì)"]
    N1 --> D["api-c"]
    N2 --> A
    N2 --> B
    N2 --> D
```

Nếu chỉ chỉnh `api-b down` trên edge-1, **edge-2 vẫn có thể gửi request đến api-b**. Do đó, điều kiện “drained” phải được kiểm chứng trên toàn bộ data plane hoặc tại một cơ chế điều phối chung.

Một chiến lược tổng quát:

1. Công bố peer cần bảo trì và phiên bản cấu hình mong muốn.
2. Áp thay đổi vào tất cả proxy/controller liên quan theo thứ tự có kiểm soát.
3. Kiểm tra từng instance đã dùng release mới; `nginx -t` thành công ở mọi nơi.
4. Kiểm tra request mới tới peer mục tiêu đã về 0 từ **tất cả nguồn đáng tin**.
5. Chờ inflight/session cũ về mức cho phép rồi bảo trì.
6. Sau khi phục hồi readiness, đưa lại peer vào vòng chọn ở tất cả nơi liên quan.

Khi dùng Kubernetes Service/Ingress, service mesh hoặc external LB, cách chính thống có thể là thay **readiness/endpoint membership** hoặc trọng số/cơ chế drain của LB, không phải sửa thủ công file Nginx được controller sinh ra. Cấu hình thủ công có thể bị ghi đè ngay.

### 8.1. Vấn đề trạng thái session và sticky routing

Hệ thống dùng sticky session, `ip_hash`, `hash` hoặc cookie affinity có thể gắn client với một peer cụ thể. Rút peer sẽ buộc nhiều client đi sang peer khác, có thể làm lộ vấn đề nếu session chỉ tồn tại trong RAM ở instance cũ.

Với phương án dùng `ip_hash`, Nginx có tham số `down` hữu ích để giữ một vị trí peer trong cấu trúc lựa chọn thay vì xóa dòng peer, hạn chế thay đổi mapping không cần thiết. Tuy vậy, **không có nghĩa mọi client giữ nguyên session**, vì peer bị rút tất nhiên không thể phục vụ request mới.

Nếu ứng dụng cần bảo trì gần như không gián đoạn, hãy ưu tiên session store chung, token stateless hoặc khả năng resume session ở ứng dụng. Đừng dùng affinity làm lý do để tiếp tục gửi request mới vào máy đang bảo trì.

## 9. Kết nối dài hạn: WebSocket, gRPC, SSE và download

### 9.1. WebSocket

Sau HTTP Upgrade, WebSocket là một luồng kết nối dài. Việc đặt peer `down` cho worker mới **không tự chuyển session đã nâng cấp sang peer khác**. Nếu cần bảo trì `api-b`:

- Không nhận session WebSocket mới vào `api-b`.
- Ứng dụng có thể phát thông báo chuẩn bị ngắt/kết thúc phiên khi hợp đồng hỗ trợ.
- Client nên thực hiện reconnect kèm backoff/jitter, phục hồi state hoặc đăng ký lại subscription.
- Đặt thời hạn drain và xử lý những kết nối không chịu đóng một cách có chủ đích.

### 9.2. gRPC và streaming

gRPC có unary call, server streaming, client streaming và bidirectional streaming. Với stream dài hạn, việc chuyển peer sau khi luồng đã bắt đầu thường không khả thi bằng retry HTTP proxy. Cần phân biệt module `grpc_pass` và các cơ chế retry của gRPC/client; không áp nguyên `proxy_next_upstream` của HTTP cho mọi trường hợp.

Khi bảo trì, client/ứng dụng cần biết cách kết thúc stream an toàn, resume ở offset/sequence hợp lệ hoặc retry idempotent sau kết nối đứt.

### 9.3. Tải file lớn

Nếu client đang nhận file nhiều GiB từ peer `api-b` thì hard stop có thể làm tải dở. `Range` và `If-Range` giúp client **tải tiếp đúng phiên bản** nếu endpoint hỗ trợ, nhưng không thay việc chờ request hiện có hoàn tất. Nếu file từ nhiều backend không đồng nhất phiên bản, chuyển request mới sang peer khác có thể làm checksum cuối sai.

### 9.4. Request dài và background jobs

Một HTTP POST báo cáo có thể tạo công việc mất hàng phút. Ngay cả khi client nhận 202 sớm, backend có thể tiếp tục xử lý job trong queue. `down` chỉ điều khiển lựa chọn peer tại tầng Nginx HTTP; nó không ngừng scheduler hoặc message consumer trên máy đang bảo trì.

Cần có **quy trình quiesce** ở ứng dụng: ngừng nhận công việc mới, chờ job đang chạy hoặc checkpoint theo thiết kế, sau đó mới dừng tiến trình.

## 10. Lab tự chứa: hai backend và một Nginx proxy

Mục tiêu là quan sát sự khác nhau giữa **trước** và **sau** khi đặt `down`. Mọi dịch vụ bind `127.0.0.1` và dùng cổng lab để tránh ảnh hưởng mạng bên ngoài.

### 10.1. Chuẩn bị hai backend HTTP

Trong hai terminal Linux có Python 3:

```bash
mkdir -p /tmp/nginx-maint-a /tmp/nginx-maint-b
printf 'backend-a\n' > /tmp/nginx-maint-a/index.html
printf 'backend-b\n' > /tmp/nginx-maint-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-maint-a
python3 -m http.server 19101 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-maint-b
python3 -m http.server 19102 --bind 127.0.0.1
```

Kiểm tra:

```bash
curl -sS http://127.0.0.1:19101/
curl -sS http://127.0.0.1:19102/
```

Kết quả kỳ vọng lần lượt là `backend-a` và `backend-b`.

### 10.2. Tạo cấu hình Nginx lab riêng

Lưu nội dung dưới đây ở `/tmp/nginx-maint-lab.conf` trong **môi trường thử nghiệm**:

```nginx
worker_processes 2;
pid /tmp/nginx-maint-lab.pid;
error_log /tmp/nginx-maint-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format maint_demo
        '"$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status"';

    access_log /tmp/nginx-maint-lab-access.log maint_demo;

    upstream lab_pool {
        zone lab_pool 64k;
        server 127.0.0.1:19101;
        server 127.0.0.1:19102;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://lab_pool;
            proxy_connect_timeout 1s;
            proxy_read_timeout 5s;
            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

Đây là file cấp `main` độc lập cho lab, **không dán nguyên khối `events`/`http` vào một `nginx.conf` đang có các khối đó**. File PID và log riêng giảm nguy cơ trùng với Nginx hệ thống, nhưng vẫn phải bảo đảm các cổng 18080/19101/19102 chưa được dùng.

Kiểm tra và khởi động **chính instance lab**:

```bash
sudo nginx -t -c /tmp/nginx-maint-lab.conf
sudo nginx -c /tmp/nginx-maint-lab.conf
```

### 10.3. Baseline trước khi rút peer

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 30 /tmp/nginx-maint-lab-access.log
```

Khi hai backend khỏe và dùng round robin mặc định, thường sẽ thấy cả `backend-a` và `backend-b` ở các lượt gọi. Không dựa vào thứ tự cố định từng dòng, vì trạng thái connection, worker và retry có thể khiến thứ tự quan sát khác dự kiến.

### 10.4. Đặt backend B vào trạng thái down

Trong file `/tmp/nginx-maint-lab.conf`, chỉ sửa dòng thứ hai của `lab_pool`:

```nginx
upstream lab_pool {
    zone lab_pool 64k;
    server 127.0.0.1:19101;
    server 127.0.0.1:19102 down;
}
```

Kiểm tra và reload đúng instance lab:

```bash
sudo nginx -t -c /tmp/nginx-maint-lab.conf
sudo nginx -s reload -c /tmp/nginx-maint-lab.conf
```

Thử lại:

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 50 /tmp/nginx-maint-lab-access.log
```

Kết quả kỳ vọng: sau khi cấu hình mới có hiệu lực cho request mới, response đến từ `backend-a`, không còn chọn `19102`. Dựa vào cột `upstream_addr` và timestamp để phân biệt request cũ có thể xuất hiện ngay gần thời điểm reload.

**Điểm cần hiểu:** Python HTTP server B vẫn chạy. Bạn vẫn có thể gọi trực tiếp:

```bash
curl -sS http://127.0.0.1:19102/
```

và nhận `backend-b`. Đây là bằng chứng rằng `down` điều khiển **bộ lựa chọn upstream của Nginx**, không dừng backend hoặc chặn mọi đường truy cập trực tiếp.

### 10.5. Mô phỏng bảo trì và đưa peer vào lại

Sau khi đã xác minh Nginx không gửi request mới đến B, bạn có thể dừng **terminal B của lab** bằng `Ctrl+C`. Backend A vẫn phục vụ request qua proxy.

Khởi động lại backend B và kiểm tra trực tiếp `curl http://127.0.0.1:19102/`. Chỉ khi B ổn định, bỏ `down` khỏi dòng `server 127.0.0.1:19102;`; chạy `nginx -t -c ...` rồi `nginx -s reload -c ...`. Gửi nhiều request qua cổng 18080 và kiểm tra B đã nhận traffic trở lại.

Dừng đúng Nginx instance lab sau khi hoàn thành:

```bash
sudo nginx -s quit -c /tmp/nginx-maint-lab.conf
```

Không dùng lệnh `systemctl restart nginx` của dịch vụ production để “dọn lab”: file lab có PID riêng và nên được quản lý bằng lệnh tham chiếu chính cấu hình lab.

### 10.6. Giới hạn của lab

Python `http.server` chỉ dùng để chứng minh cân bằng tải giữa hai backend đơn giản; nó không mô phỏng tải cao, TLS, WebSocket, request dài, trạng thái DB hay graceful shutdown phức tạp. Để kiểm tra drain thật sự, cần bổ sung ứng dụng có metric **in-flight requests** và endpoint cố ý xử lý chậm, sau đó xác nhận Nginx ngừng gửi request mới trong khi request đang chạy được hoàn tất theo chính sách.

## 11. Rollback và ứng phó khi rút peer gây quá tải

Rút một peer giảm tổng capacity. Nếu hai peer còn lại không chịu nổi lưu lượng, có thể thấy tăng timeout, `502/503/504`, latency p95/p99 hoặc tài nguyên CPU/memory vượt ngưỡng.

### 11.1. Trường hợp chưa bắt đầu bảo trì

Nếu backend B vẫn khỏe và chỉ vừa được đánh dấu `down`, cách quay lui nhanh là:

1. Khôi phục bản cấu hình known-good hoặc bỏ `down` đúng peer.
2. Chạy `nginx -t`; không reload nếu test thất bại.
3. Reload theo quy trình vận hành.
4. Kiểm tra request mới có phân bố trở lại trên các peer và lỗi giảm.

Không nên “sửa nóng” một peer khác hoặc tăng retry vô hạn để chống quá tải: điều này làm khó phân tích nguyên nhân.

### 11.2. Trường hợp đã tắt ứng dụng để bảo trì

Nếu peer B đang bị tắt hoặc chưa đạt readiness, **không bỏ `down` chỉ để nhận thêm traffic**. Phương án an toàn có thể là:

- Tạm dừng rollout các peer còn lại.
- Scale thêm capacity ở peer khác hoặc dùng nhóm dự phòng thực sự khỏe.
- Chờ bảo trì B hoàn tất rồi kiểm tra readiness và đưa lại vào pool.
- Áp chính sách giảm tải có kiểm soát ở edge khi cần, thay vì phát request tới backend đang chết.

### 11.3. Khi Nginx không áp dụng được cấu hình mới

Nếu `nginx -t` thất bại trước reload, **không gửi reload**, sửa file cho đúng. Nếu master từ chối reload do lỗi runtime, nó thường tiếp tục dùng cấu hình cũ; cần đọc error log để xác minh, không tự kết luận peer đã rời vòng chọn.

Phải xác nhận **cấu hình trên đĩa** và **trạng thái đang phục vụ** tương thích. Một lần gửi lệnh thành công không bằng chứng mọi worker đã áp dụng release mới.

## 12. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Vẫn có request mới tới peer đã đặt `down` | Chưa reload đúng instance, worker cũ, config khác hoặc proxy khác chưa cập nhật | So sánh release, `nginx -T`, timestamp và log từng instance |
| Đặt `down` xong ứng dụng nhận 502/503 | Không còn peer khỏe hoặc capacity không đủ | Xác nhận số peer sẵn sàng và readiness trước khi rút |
| Client 200 nhưng backend bảo trì còn kết nối | Request/connection đã tạo trước reload hoặc đường bypass | Xem in-flight metrics, connection state và nguồn lưu lượng |
| `max_fails` không tự rút peer đang khỏe | Passive health đòi lỗi thật | Dùng thao tác `down` chủ động |
| Bảo trì xong B vẫn không nhận traffic | Quên bỏ `down`, release chưa đồng bộ, readiness fail | Kiểm tra config và thử trực tiếp B trước khi khôi phục |
| WebSocket bị cắt khi restart backend | Session cũ không tự chuyển peer | Drain có thời hạn, thông báo và reconnect ở client |
| POST bị xử lý trùng sau retry | Lỗi mạng khi đã gửi request, retry không an toàn | Idempotency key, transaction và chính sách retry |
| Chỉ một edge Nginx còn gửi tới B | Nhiều instance chưa được áp đồng bộ | Kiểm tra từng proxy/controller |
| Kết nối tới B không giảm về 0 | Long polling/streaming, keepalive, job nền hoặc nguồn lưu lượng khác | Tách active vs idle vs background; dùng metrics ứng dụng |
| `nginx -t` thành công nhưng traffic vẫn sai | Cấu hình hợp lệ về cú pháp nhưng không đúng location/routing | Kiểm tra log `$upstream_addr` và request thực tế |
| Giảm `weight` nhưng B vẫn có request | Weight là tỷ lệ, không phải trạng thái down | Dùng `down` cho rút hoàn toàn |
| IP bị rút nhưng vẫn có traffic trực tiếp | Hệ thống khác gọi backend không qua Nginx | Kiểm kê client và đóng các đường bypass không mong muốn |

### 12.1. Câu hỏi chẩn đoán theo thứ tự

1. **Ai đang gửi request?** Proxy nào, service mesh, internal client, health checker hay background job?
2. **Ai đang chọn backend?** Nhóm `upstream` nào, `location` nào, route nào?
3. **Cấu hình có hiệu lực chưa?** `nginx -t`, log reload, release trên từng instance.
4. **Request bắt đầu lúc nào?** Trước hay sau drain?
5. **Kết nối còn lại là gì?** In-flight request, idle keepalive, WebSocket hay TCP connection từ hệ thống khác?
6. **Có đủ capacity không?** Lỗi do thiếu peer hay do backend B chưa thoát hết?
7. **Rollback có an toàn không?** Backend B đã đạt readiness chưa và trạng thái data có tương thích không?

Không nên bật log ghi cookie, token, request body hoặc URL ký số chỉ để chứng minh drain. Log upstream status và request ID thường đủ để liên kết sự kiện với metric backend.

## 13. Bài tập thực hành

### Bài tập 1. Phân biệt down và restart

Cho cấu hình:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;
    server 10.0.0.13:9000;
}
```

**Câu hỏi:** backend `10.0.0.12` có bị dừng tiến trình không? Có thể còn request đang chạy tại đó không?

**Đáp án:** `down` chỉ ngăn peer được chọn cho request mới theo cấu hình hiệu lực; nó không dừng tiến trình. Request/kết nối cũ hoặc traffic từ proxy khác có thể vẫn hoạt động.

### Bài tập 2. Tại sao giảm weight không đủ?

Nhóm muốn giảm `api-b` từ `weight=5` xuống `weight=1` rồi tắt ngay. Giải thích rủi ro.

**Đáp án:** `weight=1` vẫn cho phép api-b được chọn; request mới vẫn có thể bắt đầu ngay trước khi tắt. Cần rút hoàn toàn và xác minh không có request mới, rồi chờ in-flight kết thúc.

### Bài tập 3. Quan sát log

Sau reload, access log có:

```text
"GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.11:9000"
"GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.13:9000"
```

**Câu hỏi:** hai dòng này chứng minh điều gì và **chưa** chứng minh điều gì?

**Đáp án:** những request được log đã dùng peer A/C. Hai dòng **chưa chứng minh mọi request mới ở tất cả proxy** đều tránh B, cũng chưa chứng minh B không còn kết nối in-flight. Cần xem nhiều request ở mọi instance cùng metric backend.

### Bài tập 4. Bảo trì WebSocket

Backend B có 200 kết nối WebSocket đang mở, không tự đóng sau vài phút. Nhóm đã đặt `down` và reload.

**Yêu cầu:** nêu phương án có kiểm soát.

**Đáp án định hướng:** ngừng session mới, dùng metric đếm kết nối, cho ứng dụng gửi tín hiệu đóng/reconnect khi hỗ trợ, chấp nhận một thời hạn drain theo hợp đồng sản phẩm, đảm bảo client reconnect với backoff/jitter sang peer khỏe; đánh giá `worker_shutdown_timeout` và không giả định Nginx chuyển phiên đang mở sang server khác.

### Bài tập 5. Multi-instance

Có hai Nginx proxy `edge-1` và `edge-2` cùng trỏ tới ba backend. Operator chỉ đặt `down` ở `edge-1`.

**Câu hỏi:** vì sao backend cần bảo trì vẫn nhận request?

**Đáp án:** `edge-2` còn giữ cấu hình chọn backend đó. Cần điều phối mọi nguồn lưu lượng hoặc dùng cơ chế quản trị tập trung, xác nhận bằng log và metric tại backend.

### Bài tập 6. Tình huống rollback

Sau khi rút B, p99 latency tăng mạnh và A/C đạt 95% CPU, nhưng B chưa được bảo trì và vẫn khỏe.

**Yêu cầu:** đề xuất bước xử lý có thứ tự.

**Đáp án:** dừng tiến trình bảo trì tiếp theo; đối chiếu metric/lỗi; nếu B thật sự vẫn sẵn sàng, khôi phục cấu hình cho B tham gia lại, `nginx -t` và reload; quan sát p99/5xx/CPU, sau đó lập kế hoạch lại với capacity dự phòng. Nếu B đã bị tắt, không thêm B trước khi readiness đạt.

## 14. Checklist rút upstream trước khi bảo trì

- [ ] Định danh chính xác peer, nhóm upstream, service và tất cả proxy có thể gửi traffic.
- [ ] Các peer còn lại khỏe và đủ capacity cho tải cao nhất dự kiến trong lúc bảo trì.
- [ ] Có snapshot/release known-good và phương án rollback.
- [ ] Đã chủ động ngừng chọn peer bằng `down` hoặc cơ chế điều phối được hỗ trợ.
- [ ] `nginx -t` đạt; reload đúng instance và xem error log sau reload.
- [ ] Request **mới** được xác nhận không còn tới peer đích trên tất cả nguồn traffic.
- [ ] Có metric in-flight request, active connection, queue job và các session dài hạn cần drain.
- [ ] Có thời hạn chờ và kế hoạch reconnect/failover cho WebSocket, gRPC, SSE, download lớn.
- [ ] Không dùng retry như cách thay thế chủ động cho rút backend; POST có bảo vệ idempotency.
- [ ] Sau khi drain xong mới dừng/restart backend; tránh hard kill khi còn giao dịch quan trọng.
- [ ] Backend đạt readiness, kiểm tra trực tiếp thành công trước khi đưa vào pool.
- [ ] Bỏ `down` ở đúng nguồn cấu hình, kiểm tra và reload có kiểm soát.
- [ ] Theo dõi 5xx, p95/p99, `$upstream_addr`, CPU, connection và kết quả nghiệp vụ.
- [ ] Hoàn tất log bảo trì và chỉ tiếp tục peer kế tiếp khi nhóm ổn định.

---

### Ghi nhớ

**Rút một upstream peer khỏi lưu lượng là một quy trình, không chỉ là một dòng cấu hình.** Trong nhóm HTTP `upstream` của Nginx, `server ... down;` giúp không chọn peer đó cho request mới sau khi cấu hình có hiệu lực. Nhưng **request đang chạy, kết nối dài và traffic từ proxy khác vẫn có thể tồn tại**.

Muốn bảo trì an toàn, hãy **kiểm tra capacity → đánh dấu down → test/reload → xác minh request mới đã ngừng → drain kết nối hiện tại → bảo trì → kiểm tra readiness → đưa peer trở lại → quan sát**. `max_fails`, `fail_timeout` và retry phục vụ mục đích khác, không thay việc điều phối drain chủ động. Phân biệt rõ các bước này giúp Nginx reverse proxy duy trì khả dụng và tránh mất dữ liệu hoặc ngắt session không cần thiết trong quá trình bảo trì.
