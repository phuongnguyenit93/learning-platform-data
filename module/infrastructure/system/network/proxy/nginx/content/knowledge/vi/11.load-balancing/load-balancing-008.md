# Giới hạn kết nối tới từng máy chủ bằng max_conns và các điều kiện áp dụng

## 1. Bài toán: bảo vệ từng backend khi Nginx cân bằng tải

Trong chương **Cân bằng tải** của module **NETWORK_PROXY_NGINX**, một Nginx reverse proxy có thể phân phối HTTP request tới nhiều ứng dụng backend bằng một nhóm `upstream`. Dù thuật toán round-robin hoặc `least_conn` phân phối yêu cầu, một máy chủ vẫn có thể quá tải khi số **kết nối upstream đang hoạt động đồng thời** vượt khả năng xử lý của nó.

Ví dụ, một ứng dụng chấp nhận khoảng 20 request chậm đồng thời. Nếu một đợt tăng tải mở 100 kết nối tới ứng dụng, độ trễ và mức sử dụng tài nguyên có thể tăng, dẫn tới timeout hoặc lỗi ứng dụng. Nginx cung cấp tham số **`max_conns` trên từng `server` trong nhóm `upstream`** để giới hạn số kết nối đang hoạt động đến backend đó.

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=10;
    server 127.0.0.1:3102 max_conns=20;
}
```

Trong ví dụ, backend thứ nhất có giới hạn 10 kết nối upstream đang hoạt động và backend thứ hai có giới hạn 20. Đây **không** phải giới hạn tổng số client truy cập website và cũng không đồng nghĩa giới hạn số request mỗi giây.

Bài này giúp người học:

1. Hiểu ý nghĩa **active upstream connection** và phạm vi áp dụng của `max_conns`.
2. Viết cấu hình `max_conns` đúng chỗ, kết hợp với `upstream`, `zone` và `proxy_pass`.
3. Giải thích sự khác nhau giữa giới hạn **theo từng worker** và giới hạn **được chia sẻ giữa các worker**.
4. Nhận biết vì sao **idle keepalive connections** có thể làm tổng socket TCP quan sát được vượt `max_conns`.
5. Hiểu ứng xử khi tất cả backend chạm giới hạn, tránh nhầm `max_conns` với hàng đợi, rate limiting hoặc health check.
6. Chạy lab hai HTTP backend và các request đồng thời; đọc log và đề xuất giới hạn phù hợp với năng lực thực tế.

Kiến thức này kết nối với các chủ đề khác trong module: virtual host, `location`, reverse proxy, upstream/cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

## 2. max_conns nằm ở đâu và giới hạn cái gì?

Cú pháp của tham số `server` trong nhóm HTTP upstream:

```nginx
upstream <tên_nhóm> {
    server <địa_chỉ_backend> max_conns=<số>;
}
```

Ví dụ:

```nginx
upstream catalog_backend {
    server 10.0.0.11:8080 max_conns=30;
    server 10.0.0.12:8080 max_conns=15;
}
```

**`max_conns=N`** giới hạn tối đa **N kết nối đang hoạt động đồng thời** đến một máy chủ upstream, trong phạm vi theo dõi áp dụng của cấu hình. Giá trị mặc định **0** nghĩa là không có giới hạn từ tham số này.

Cần phân biệt hai loại `server` trong file Nginx:

- **Khối `server { ... }` bên trong `http { ... }`:** đại diện một virtual host nhận request từ client.
- **Dòng `server IP:PORT max_conns=N;` bên trong `upstream { ... }`:** đại diện một backend và thuộc tính chọn upstream.

`max_conns` **không** phải chỉ thị viết trực tiếp trong virtual host:

```nginx
# ĐÚNG: max_conns là tham số của server trong upstream.
upstream pool {
    server 127.0.0.1:3101 max_conns=5;
}

server {
    listen 127.0.0.1:18088;

    location / {
        proxy_pass http://pool;
    }
}
```

Một backend có thể nhận nhiều request theo thời gian. `max_conns=5` không có nghĩa chỉ cho phép **5 request rồi chặn vĩnh viễn**. Khi kết nối đang hoạt động kết thúc, backend lại có chỗ tiếp nhận kết nối khác.

### 2.1. Ví dụ tính công suất kết nối

Nếu một Nginx có nhóm ba backend:

```nginx
upstream orders_pool {
    zone orders_pool 64k;

    server 10.0.0.11:8080 max_conns=5;
    server 10.0.0.12:8080 max_conns=5;
    server 10.0.0.13:8080 max_conns=10;
}
```

Tổng **mức giới hạn kết nối upstream active theo cấu hình** trong nhóm là `5 + 5 + 10 = 20`, với điều kiện mỗi backend đều sẵn sàng và cơ chế đếm kết nối được chia sẻ theo `zone`. Đây không phải đảm bảo 20 request hoàn tất mỗi giây hoặc 20 client là tối đa.

Trong mô hình HTTP/1.1 đơn giản, một request đang đợi backend thường chiếm một kết nối upstream đang hoạt động. Trong hệ thống có HTTP/2 ở phía client, request multiplexing, keepalive, retry hay các giao thức khác, **không nên đồng nhất máy móc kết nối TCP, request đang xử lý và số người dùng**.

## 3. Phạm vi giới hạn: không có zone và có zone

Đây là điều kiện áp dụng quan trọng nhất của `max_conns`.

### 3.1. Không có vùng nhớ dùng chung: giới hạn theo worker

Nginx có thể chạy nhiều **worker process**. Nếu nhóm upstream **không** được đặt trong shared memory zone, theo tài liệu Nginx, giới hạn `max_conns` được áp dụng **riêng cho từng worker**.

```nginx
# Giới hạn theo worker nếu upstream không có zone.
upstream app_pool {
    server 127.0.0.1:3101 max_conns=5;
}
```

Giả sử Nginx có bốn worker. Trong trường hợp mỗi worker đều đang sử dụng backend này, tổng kết nối active đến backend có thể đạt **xấp xỉ 4 × 5 = 20**, thay vì 5 trên toàn instance.

```text
Nginx instance: 4 workers
      |
      +-- worker 1 --> backend A: tối đa 5 active
      +-- worker 2 --> backend A: tối đa 5 active
      +-- worker 3 --> backend A: tối đa 5 active
      +-- worker 4 --> backend A: tối đa 5 active
                              |
                              v
                      Có thể ~20 active
```

Công thức `workers × max_conns` chỉ cho thấy **khả năng tổng lớn hơn mức mong đợi**, không phải lời hứa luôn có đúng từng ấy kết nối. Số worker và tải thực phụ thuộc cấu hình và thời điểm.

Vì vậy, nếu mục tiêu là bảo vệ một backend ở mức tổng số kết nối active **trên một Nginx instance**, không nên chỉ nhìn `max_conns` rồi bỏ qua việc nhóm có `zone` hay không.

### 3.2. Có shared memory zone: phối hợp đếm kết nối giữa worker

Chỉ thị `zone` đặt nhóm upstream vào một vùng nhớ dùng chung:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=5;
}
```

Ở đây, thông tin trạng thái của nhóm upstream được chia sẻ giữa các worker trên **cùng Nginx instance**. `max_conns=5` được kiểm soát dựa trên số kết nối active chung giữa các worker, thay vì mỗi worker có ngân sách 5 riêng.

```text
                   Shared zone app_pool
                   active A <= 5
                     /   |    \
                    /    |     \
                 worker worker worker
                    \    |     /
                     \   |    /
                      backend A
```

**`zone app_pool 64k;`** khai báo tên và kích thước vùng nhớ chung. `64k` là ví dụ cho một nhóm nhỏ, **không phải công thức kích thước đủ cho mọi số lượng backend**. Nhiều peer, dữ liệu trạng thái hoặc tính năng khác có thể cần vùng lớn hơn; cần để `nginx -t` và cấu hình thực tế xác minh.

**Giới hạn của shared zone:** `zone` trong một Nginx instance không tự chia sẻ số đếm với **một Nginx instance khác** hoặc một replica khác trong Kubernetes. Nếu hai Nginx độc lập cùng proxy đến backend A, mỗi instance có thể tuân thủ giới hạn riêng của nó nhưng **tổng toàn hệ thống** vẫn cao hơn giới hạn mà một instance nhìn thấy.

### 3.3. So sánh nhanh

| Cấu hình | Phạm vi thực tế của `max_conns=5` |
| --- | --- |
| Một worker, không `zone` | Tối đa 5 kết nối active tới peer trên worker đó |
| Bốn worker, không `zone` | Mỗi worker tối đa 5; tổng có thể gần 20 |
| Bốn worker, có `zone` | Giới hạn 5 kết nối active được phối hợp giữa các worker của instance |
| Hai Nginx instance, mỗi instance có `zone` | Mỗi instance giới hạn riêng; không có bộ đếm toàn cụm |
| Có idle keepalive | Tổng socket **active + idle** có thể vượt số `max_conns`, xem mục 4 |

## 4. Kết nối active và idle keepalive không giống nhau

`max_conns` kiểm soát **active connections**. Một kết nối upstream **idle keepalive** là socket TCP còn mở để có thể tái sử dụng nhưng hiện không dùng để xử lý request đang hoạt động.

Ví dụ với upstream HTTP:

```nginx
upstream app_pool {
    zone app_pool 64k;

    server 127.0.0.1:3101 max_conns=5;
    keepalive 16;
}

server {
    listen 127.0.0.1:18089;

    location / {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

**`keepalive 16;`** là cấu hình cache tối đa một số kết nối upstream **idle** theo worker; nó **không** giới hạn số kết nối active và cũng không phải con số tối đa mọi socket đang mở đến backend. Trong lab này, `proxy_http_version 1.1` và việc xóa header `Connection` không cần thiết làm nền cho tái sử dụng kết nối HTTP phù hợp; tính tương thích còn tùy backend.

Theo tài liệu Nginx, khi có idle keepalive connections, nhiều worker và shared memory, **tổng số kết nối active + idle đến upstream vẫn có thể vượt `max_conns`**.

Minh họa mang tính khả năng:

```text
max_conns = 5 active

5 active connections       <= 5 : có thể hợp lệ
3 active + 8 idle TCP      = 11 : tổng socket > 5 vẫn có thể xảy ra
```

Vì vậy, nếu chạy `ss -tan` và đếm socket TCP tới backend thấy nhiều hơn 5, chưa thể kết luận `max_conns` bị lỗi. Cần phân biệt socket active đang phục vụ request với socket idle keepalive. Trạng thái TCP `ESTABLISHED` **không** đồng nghĩa “đang xử lý HTTP request”.

### 4.1. Muốn phép thử dễ giải thích thì làm gì?

Trong lần thực hành đầu:

- Chưa bật `keepalive` ở upstream.
- Sử dụng `zone` để tránh ngân sách tách biệt giữa các worker.
- Giữ backend chờ vài giây trước khi trả response, nhằm quan sát request đồng thời.
- Sau khi hiểu kết quả mới bật keepalive và so sánh số socket mở.

Nếu yêu cầu vận hành là một giới hạn **tổng TCP socket cứng trên backend**, không thể chỉ dựa vào `max_conns` như một cơ chế duy nhất. Cần đánh giá cả idle keepalive, số Nginx instance, các client không qua proxy và khả năng giới hạn phía ứng dụng/hạ tầng.

## 5. max_conns không đồng nghĩa hàng đợi hay chống quá tải hoàn chỉnh

Giả sử hai backend đều có `max_conns=1` và mỗi request mất 4 giây. Khi 10 request tới gần như cùng lúc, Nginx có thể chỉ cấp các kết nối upstream active cho những peer còn khả dụng.

Khi **mọi peer đủ điều kiện đều đã đạt giới hạn**, Nginx không mặc nhiên xếp phần request dư vào một hàng đợi chỉ vì đã cấu hình `max_conns`. Tùy phiên bản, thuật toán chọn peer và các chỉ thị khác, các request không chọn được upstream có thể lỗi sớm, thường biểu hiện bằng lỗi nhóm 5xx và log tương ứng.

**Không giả định tất cả 10 request sẽ lần lượt hoàn thành sau 20 giây.** Muốn có hành vi chờ theo hàng đợi cần một cơ chế queue phù hợp với phiên bản/edition và thiết kế hệ thống; chỉ thị `queue` của nhóm upstream là tính năng có điều kiện về sản phẩm, không phải khả năng mặc định của mọi bản Nginx nguồn mở.

Các cơ chế khác vẫn quan trọng:

| Cơ chế | Vai trò | Không nên nhầm với `max_conns` |
| --- | --- | --- |
| `least_conn` | Chọn peer đang có ít kết nối active hơn theo thuật toán | Không tự đặt giới hạn kết nối |
| `weight` trên upstream server | Tác động tỷ lệ phân phối, tùy thuật toán | Không thay con số giới hạn active của peer |
| `max_fails` và `fail_timeout` | Theo dõi lỗi và khả năng tạm coi peer không sẵn sàng theo quy tắc passive health | Không giới hạn số active connection |
| `proxy_connect_timeout` | Giới hạn thời gian chờ thiết lập kết nối upstream | Không tạo queue cho peer đang bận |
| `proxy_read_timeout` | Giới hạn thời gian chờ giữa các lần đọc upstream | Không giới hạn concurrency |
| `limit_conn` | Giới hạn các kết nối/request phía client theo khóa trong HTTP module | Không giới hạn trực tiếp từng upstream peer |
| `limit_req` | Giới hạn tốc độ request theo khóa | Không đo trực tiếp số kết nối upstream active |
| `keepalive` | Cache các upstream socket idle để tái sử dụng | Không là trần số socket active hay tổng socket |

### 5.1. Thuật toán least_conn có thay thế max_conns không?

Không. `least_conn` ưu tiên backend có ít active connection tương đối theo trọng số, nhưng khi tải tăng, mọi backend vẫn có thể nhận nhiều kết nối. `max_conns` thêm một điều kiện để peer không nhận kết nối active mới khi đã đạt ngưỡng trong phạm vi đếm.

Ví dụ:

```nginx
upstream api_pool {
    zone api_pool 64k;
    least_conn;

    server 10.0.0.11:8080 weight=1 max_conns=5;
    server 10.0.0.12:8080 weight=2 max_conns=10;
}
```

Backend thứ hai có trọng số cao hơn và giới hạn active lớn hơn. Đây là một **quyết định năng lực có chủ đích**, không phải công thức tự động: cần đo độ trễ, CPU, RAM, số worker ứng dụng, pool kết nối DB và năng lực thực tế của từng backend để chọn.

### 5.2. max_fails không có nghĩa hết chỗ kết nối

`max_fails` và `fail_timeout` ảnh hưởng cách Nginx đánh giá một peer sau những lần giao tiếp thất bại. Một peer đang đầy active connections vì `max_conns` không đồng nghĩa dịch vụ bị lỗi hoặc tiến trình đã chết.

Không dùng việc đánh dấu peer “down” bằng tay chỉ để giải quyết tình trạng tải vượt giới hạn, nếu mục tiêu thực tế là cho phép xử lý một số request active và từ chối phần còn lại. Hãy xác định đúng vấn đề: năng lực tải, health, queue hay rate.

## 6. Lab hai backend HTTP để tái hiện giới hạn

### 6.1. Chuẩn bị

Cần một máy Linux có Nginx, Node.js (hoặc hai HTTP backend tương đương), curl và quyền quản lý cấu hình Nginx. Lab chỉ dùng loopback:

- Nginx: `127.0.0.1:18088`.
- Backend A: `127.0.0.1:3101`.
- Backend B: `127.0.0.1:3102`.
- Hostname thử nghiệm: `capacity.lab.test`.

Chọn cổng riêng để không ảnh hưởng website đang chạy trên 80/443. `--resolve` cho phép curl gửi đúng hostname mà không thay DNS hệ thống.

Trước khi chỉnh Nginx, xem version và các file được nạp:

```bash
nginx -v
curl --version
sudo nginx -T
```

Trên nhiều bản phân phối, file trong `/etc/nginx/conf.d/*.conf` được include từ `http { ... }`. Hãy xác định điều này trên máy đang dùng. Nếu đã nằm trong ngữ cảnh `http`, không bọc thêm một khối `http { }`.

### 6.2. Backend mô phỏng request chậm

Tạo file `backends.js` trong thư mục lab riêng:

```javascript
const http = require("node:http");

function startBackend(id, port) {
  let active = 0;

  const server = http.createServer((req, res) => {
    active++;
    console.log("BEGIN " + id + " active=" + active + " " + req.url);

    let recorded = false;
    res.on("close", () => {
      if (recorded) return;
      recorded = true;
      active--;
      console.log("END   " + id + " active=" + active);
    });

    // Request /slow/* sẽ giữ kết nối khoảng 4 giây.
    const delayMs = req.url.startsWith("/slow") ? 4000 : 0;

    setTimeout(() => {
      if (res.destroyed) return;
      res.writeHead(200, {
        "Content-Type": "text/plain; charset=utf-8",
        "X-Backend-ID": id
      });
      res.end("backend=" + id + " uri=" + req.url + "\n");
    }, delayMs);
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(id + " listening on 127.0.0.1:" + port);
  });
}

startBackend("A", 3101);
startBackend("B", 3102);
```

Script in số request đang được xử lý ở mỗi backend để dễ đối chiếu. Một request `/slow` giữ kết nối trước khi trả response khoảng 4 giây. **Đây là backend học tập**, không có xác thực, kiểm soát body hoặc giới hạn tài nguyên phù hợp production. Chỉ chạy trong mạng loopback lab.

Khởi động trong terminal riêng:

```bash
node backends.js
```

Xác minh backend **trực tiếp**:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3101/health'
curl --noproxy '*' -i 'http://127.0.0.1:3102/health'
```

Hai response phải trả 200 và có header `X-Backend-ID: A` hoặc `X-Backend-ID: B`. Nếu lệnh trực tiếp thất bại, xử lý tiến trình/cổng trước khi kiểm thử Nginx.

### 6.3. Cấu hình Nginx: mỗi backend chỉ một active connection

Giả sử file `/etc/nginx/conf.d/max-conns-lab.conf` được include trong `http`:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    least_conn;

    server 127.0.0.1:3101 max_conns=1;
    server 127.0.0.1:3102 max_conns=1;
}

server {
    listen 127.0.0.1:18088 default_server;
    server_name capacity.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        proxy_pass http://lab_capacity_pool;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # Lab không cache upstream idle keepalive:
        proxy_set_header Connection "close";

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;

        # Header giúp quan sát upstream Nginx đã thử.
        add_header X-Upstream-Addr $upstream_addr always;
        add_header X-Upstream-Status $upstream_status always;
    }
}
```

Điểm then chốt:

- `zone lab_capacity_pool 64k;` giúp chia sẻ trạng thái upstream giữa worker.
- `max_conns=1` áp dụng **riêng từng backend**. Hai backend đồng thời có thể nhận khoảng hai kết nối active trong phép thử.
- `least_conn` chọn backend theo số kết nối active tương đối, nhưng không bỏ qua ngưỡng `max_conns`.
- Lab không khai báo `keepalive` trong upstream và gửi `Connection: close` để số socket dễ quan sát. Trong cấu hình thực tế, quyết định keepalive còn phụ thuộc đặc tính tải.
- `X-Upstream-Addr` và `X-Upstream-Status` là header chẩn đoán. Trên hệ production không nên mặc định công khai địa chỉ backend nội bộ; có thể chỉ ghi các biến này vào access log.

Kiểm tra cú pháp rồi mới nạp lại:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu Nginx không dùng systemd, dùng lệnh quản lý tiến trình/dịch vụ phù hợp. Nếu `nginx -t` báo lỗi trùng socket hoặc vùng nhớ, xử lý xung đột trong phạm vi lab trước khi reload; không ghi đè cấu hình production.

### 6.4. Kiểm tra từng request khi tải thấp

Kiểm tra Nginx trực tiếp:

```bash
curl --noproxy '*' -i \
  --resolve 'capacity.lab.test:18088:127.0.0.1' \
  'http://capacity.lab.test:18088/nginx-health'
```

Response từ Nginx có `nginx ok`, chưa chứng minh backend hoạt động.

Tiếp theo gọi backend qua proxy:

```bash
curl --noproxy '*' -i \
  --resolve 'capacity.lab.test:18088:127.0.0.1' \
  'http://capacity.lab.test:18088/health'
```

Dự kiến HTTP 200, header `X-Backend-ID` cho biết A hoặc B, và `X-Upstream-Addr` cho biết địa chỉ upstream được Nginx gọi. Gọi vài lần để quan sát cách phân phối, nhưng đừng đòi đúng thứ tự A–B tuyệt đối vì thuật toán, số kết nối đang hoạt động và thời điểm thực tế có thể ảnh hưởng lựa chọn.

## 7. Thực nghiệm tải đồng thời và cách đọc kết quả

### 7.1. Phát tám request chậm gần như đồng thời

Dùng Bash (trên máy có `seq`):

```bash
for i in $(seq 1 8); do
  (
    curl --noproxy '*' -sS -o /dev/null \
      -w "request=$i status=%{http_code} total=%{time_total}s\n" \
      --resolve 'capacity.lab.test:18088:127.0.0.1' \
      "http://capacity.lab.test:18088/slow?id=$i"
  ) &
done
wait
```

Đây là phép thử **tạo đồng thời**, không phải bài benchmark độ tin cậy cao. Các request được phát vào gần cùng thời điểm nhưng vẫn có sai khác do scheduler, thời gian thiết lập kết nối và hệ điều hành.

Với cấu hình `max_conns=1` mỗi backend, `zone` và không dùng cache keepalive ở lab:

- Hai backend chỉ nhận giới hạn active connection theo ngân sách cấu hình trong một Nginx instance.
- Một số request có thể hoàn tất sau khoảng 4 giây và trả 200.
- Các request dư đến khi tất cả peer đều bận **có thể thất bại nhanh** thay vì được Nginx xếp hàng tự động.
- Số lượng mã 200/5xx thực tế không nhất thiết là một tỷ lệ cứng vì các request bắt đầu/kết thúc không đồng thời tuyệt đối, còn tùy phiên bản và chính sách retry.

Ghi lại **status từng request**, thời gian thực, log BEGIN/END ở backend và upstream log của Nginx trước khi kết luận. Không chỉ dựa vào một lần chạy để công bố capacity production.

### 7.2. Thử ngưỡng khác

Sau khi có baseline, đổi thành:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    least_conn;

    server 127.0.0.1:3101 max_conns=2;
    server 127.0.0.1:3102 max_conns=2;
}
```

Đây là **cấu hình thay thế** cho upstream cũ: chỉ có một khối `upstream lab_capacity_pool` trong cấu hình cuối. Chạy `nginx -t`, reload và lặp lại phép thử tám request đồng thời. So sánh mức active trên từng backend và tỷ lệ request nhận 200 hoặc lỗi.

Trong lab có 2 backend, nếu cả hai sẵn sàng, ngân sách active ở lần thứ hai là khoảng 4; không có nghĩa chính xác 4 request sẽ thành công ở mọi lịch trình tải.

### 7.3. Bỏ zone để quan sát khác biệt theo worker

Chỉ làm trong lab, bỏ dòng:

```nginx
zone lab_capacity_pool 64k;
```

Đồng thời đặt `max_conns=1` và dùng nhiều worker nếu môi trường hỗ trợ. Sau đó đo số active connection mỗi backend.

Nếu một worker đơn lẻ thì khác biệt không dễ thấy. Với nhiều worker, tổng active tới backend có thể vượt 1 do **mỗi worker có ngân sách riêng**. Không diễn giải kết quả khi không biết Nginx đang có bao nhiêu worker process. Nhớ khôi phục cấu hình có `zone` sau phép thử khi muốn giới hạn phối hợp trong một instance.

### 7.4. Thử idle keepalive (phần nâng cao)

Khi đã hiểu giới hạn active, có thể cấu hình một nhóm có `keepalive` và bật tái sử dụng HTTP/1.1:

```nginx
upstream lab_capacity_pool {
    zone lab_capacity_pool 64k;
    server 127.0.0.1:3101 max_conns=2;
    server 127.0.0.1:3102 max_conns=2;
    keepalive 8;
}

server {
    listen 127.0.0.1:18090;
    server_name keepalive.lab.test;

    location / {
        proxy_pass http://lab_capacity_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Đo socket TCP đang mở sau khi chạy nhiều request và so với số active request do backend ghi nhận. **Tổng socket ESTABLISHED có thể vượt `max_conns` vì socket idle**, đặc biệt khi nhiều worker tham gia; đây không phải bằng chứng về việc Nginx vượt giới hạn **active**.

Đoạn cấu hình này là ví dụ **thay thế** hoặc tách biệt cho bài nâng cao; không đặt một upstream trùng tên nhiều lần khi đã có upstream của lab cũ.

## 8. Đo lường: cần xem gì thay vì chỉ nhìn HTTP 200?

Khi cân bằng tải, mỗi lần kiểm thử phải nối được request phía client với backend và trạng thái upstream đã chọn.

### 8.1. Log format gợi ý

Định nghĩa ở ngữ cảnh `http`:

```nginx
log_format upstream_capacity
    'remote=$remote_addr request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

Áp dụng trong `server` lab:

```nginx
access_log /var/log/nginx/upstream-capacity-access.log upstream_capacity;
```

Những biến quan trọng:

| Biến | Ý nghĩa |
| --- | --- |
| `$upstream_addr` | Địa chỉ một hoặc nhiều upstream đã được thử |
| `$upstream_status` | Mã HTTP trả về ở upstream attempt nếu có |
| `$upstream_connect_time` | Thời gian kết nối đến upstream |
| `$upstream_response_time` | Thời gian nhận upstream response |
| `$request_time` | Tổng thời gian xử lý request tại Nginx |
| `$status` | Mã response cuối Nginx gửi cho client |

Nếu request không chọn được backend, các trường upstream có thể không có địa chỉ như ở request thành công. Nếu retry xảy ra, một request có thể có **nhiều giá trị upstream**; không được diễn giải một trường log như thể luôn có đúng một backend.

### 8.2. Log Nginx và backend

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/upstream-capacity-access.log
sudo ss -tan
```

Tên và đường dẫn log có thể khác theo bản cài. Trong môi trường container, log thường chuyển tới stdout/stderr. `nginx -T` có thể in thông tin nhạy cảm trong cấu hình, cần kiểm duyệt trước khi chia sẻ.

Để quan sát concurrency, nên đo **số request đang thực sự xử lý** ở backend, số kết nối active upstream từ thống kê đáng tin và số socket idle. Chỉ đếm toàn bộ socket TCP `ESTABLISHED` bằng `ss` không phân biệt được active với idle keepalive.

### 8.3. Những chỉ số cần theo dõi production

- Số active upstream connection theo backend/instance (nếu có metric phù hợp).
- Số request in flight, thời gian xử lý, throughput và tỷ lệ 2xx/4xx/5xx.
- Tỷ lệ timeout, connection refused, retry và backend bị chọn lại.
- CPU, RAM, thread/process pool, DB connection pool và độ dài queue nội bộ backend.
- Số socket idle keepalive, giới hạn file descriptor, áp lực kết nối.
- Phân phối giữa backend, thời gian phản hồi theo phần trăm (p50/p95/p99) và tình trạng khi một backend mất khả năng phục vụ.

Đừng dựa vào một con số `max_conns` để suy ra backend có đủ CPU/DB connection hay không. Giới hạn kết nối giúp kiểm soát một dạng đồng thời, không thay thế quan sát ứng dụng.

## 9. Tương tác với retry, lỗi backend và health

### 9.1. Khi một backend không kết nối được

Nếu backend A tắt, Nginx có thể thử backend B tùy cấu hình chọn peer và `proxy_next_upstream`. Tham số `max_conns` vẫn áp dụng đối với các kết nối active tới B; việc A hỏng không làm tăng tự động giới hạn của B.

`proxy_next_upstream` quy định các điều kiện thử upstream khác; nó không bảo đảm mọi request được retry, đặc biệt khi response đã bắt đầu gửi tới client hoặc body/method có hạn chế retry. Không dùng retry làm cơ chế vượt qua mọi backend quá tải.

Ví dụ:

```nginx
location / {
    proxy_pass http://lab_capacity_pool;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;
    proxy_next_upstream error timeout;
}
```

Trong trường hợp đặc biệt, một peer có thể không đủ điều kiện chọn vì giới hạn kết nối thay vì vì lỗi socket. Phải xem log và trạng thái peer thật trước khi gọi đó là “server down”.

### 9.2. max_fails và fail_timeout

Ví dụ:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:8080 max_conns=10 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_conns=10 max_fails=3 fail_timeout=10s;
}
```

Ở đây:

- `max_conns=10`: giới hạn active upstream connections của từng peer.
- `max_fails=3` và `fail_timeout=10s`: điều chỉnh cách đánh giá lỗi thất bại thụ động của peer trong cửa sổ thời gian và thời gian tạm không chọn peer theo hành vi Nginx.

Các tham số có thể bổ trợ nhau nhưng không có chung đơn vị hay nhiệm vụ. Tăng `max_fails` không mở rộng capacity, và tăng `max_conns` không sửa được một backend đang trả HTTP sai định dạng.

### 9.3. Một backend chậm ảnh hưởng thế nào?

Backend chậm giữ các kết nối active lâu hơn. Với cùng lưu lượng đến, số kết nối đồng thời thường tăng vì mỗi kết nối được giữ lâu hơn. `max_conns` vì vậy đặc biệt có ích để giới hạn số kết nối từ Nginx gây áp lực lên backend chậm, nhưng request dư có thể lỗi sớm nếu không có cơ chế hấp thụ lưu lượng.

Về mặt thiết kế, cần phối hợp timeout hợp lý, năng lực xử lý backend và, nếu cần, một hàng đợi có kiểm soát ở tầng được hỗ trợ. Không tăng giới hạn liên tục để che hiện tượng backend có độ trễ rất cao.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| `max_conns=10` nghĩa tối đa 10 request mỗi giây | Sai; giới hạn số active upstream connection, không phải RPS |
| `max_conns=10` nghĩa tối đa 10 client kết nối tới Nginx | Sai; client-facing connection nằm ở chiều khác |
| Có 4 worker mà không `zone` vẫn chỉ tối đa 10 kết nối toàn instance | Sai; thường là giới hạn theo từng worker |
| Đã dùng `zone` nên tất cả replica Nginx chia sẻ cùng bộ đếm | Sai; vùng nhớ chung ở phạm vi instance |
| `ss` thấy 20 socket ESTABLISHED nghĩa `max_conns=10` bị vô hiệu | Chưa chắc; có thể nhiều idle keepalive socket |
| `keepalive 16` là trần tổng kết nối TCP tới backend | Sai; chủ yếu liên quan cache kết nối upstream idle |
| Nginx tự xếp hàng chờ khi backend chạm max_conns | Không mặc nhiên; phải kiểm tra tính năng queue nếu cần |
| `least_conn` tự đảm bảo mỗi backend không quá tải | Không; thuật toán chọn peer không phải giới hạn active |
| `max_fails` đo số kết nối đang mở | Không; nó theo dõi các lần thất bại theo chính sách |
| Tăng `proxy_read_timeout` giải quyết giới hạn active | Không; timeout dài đôi khi khiến kết nối active bị giữ lâu hơn |
| max_conns bảo vệ cả kết nối không đi qua Nginx | Không; kết nối trực tiếp tới backend nằm ngoài bộ đếm của Nginx |
| Có nhiều upstream group trỏ cùng IP thì tự động có một giới hạn toàn cục | Không; phải xem cách nhóm và các đường kết nối được tổ chức |

## 11. Bài tập thực hành

### Bài 1 — Tính phạm vi giới hạn

Một Nginx có bốn worker, upstream không dùng `zone`, mỗi peer cấu hình `max_conns=6`.

1. Giải thích tối đa active connection theo worker đến một peer.
2. Ước lượng tổng active connection có thể xuất hiện trên cả bốn worker.
3. Thêm `zone` và giải thích vì sao ý nghĩa giới hạn thay đổi.
4. Giả sử thêm một Nginx instance độc lập: giới hạn của cả cụm có còn bằng 6 không?

### Bài 2 — Tái hiện áp lực tải

Dùng lab ở mục 6 và 7, tạo tám request `/slow` gần như đồng thời. Thu thập:

- Số request trả 200, số request báo lỗi và thời gian từng request.
- Log BEGIN/END và mức active cao nhất ở từng backend.
- Các dòng log Nginx tương ứng và upstream được chọn.

Giải thích vì sao không thể yêu cầu tất cả request tự động được xếp hàng rồi trả 200 chỉ nhờ `max_conns`.

### Bài 3 — So sánh có zone và không zone

Dùng nhiều worker để thử:

```nginx
upstream pool_test {
    server 127.0.0.1:3101 max_conns=1;
}
```

Sau đó thêm:

```nginx
zone pool_test 64k;
```

Đo mức active tổng của peer và giải thích phạm vi đếm. Mỗi lần thử chỉ dùng **một** cấu hình upstream có hiệu lực và chạy `nginx -t` rồi reload.

### Bài 4 — Tác động của keepalive

Bật `keepalive` trong upstream, cấu hình HTTP/1.1 và tái sử dụng kết nối. Quan sát số socket TCP còn mở sau khi request hoàn tất, so với số request active. Giải thích tại sao `max_conns` không phải trần tổng socket khi có idle keepalive.

### Bài 5 — Chọn năng lực khác nhau

Một backend A có 2 worker ứng dụng, backend B có 8 worker và nhiều RAM hơn. Hãy đề xuất một **giả thuyết ban đầu** về `weight` và `max_conns` theo năng lực đo được, chạy thử có tải, xem p95 latency/tỷ lệ lỗi, rồi điều chỉnh. Không tự suy ra B luôn nhanh gấp bốn chỉ vì nhiều worker hơn: CPU, I/O, truy vấn DB và hành vi ứng dụng có thể khác.

### Bài 6 — Phân biệt công cụ giới hạn

Với yêu cầu “một IP client chỉ được gửi 20 request/giây”, “một backend chỉ nhận 10 kết nối active” và “toàn hệ thống không dùng quá 50 kết nối DB”, hãy chọn cơ chế phù hợp:

- `limit_req` cho tốc độ request theo key phía client;
- `max_conns` cho số kết nối upstream active do Nginx quản lý;
- pool/giới hạn kết nối DB tại ứng dụng hoặc tầng DB cho tài nguyên DB.

Giải thích vì sao ba bài toán không thể được giải quyết đầy đủ bằng duy nhất `max_conns`.

## 12. Tiêu chí hoàn thành

Một bài thực hành đạt yêu cầu khi có thể:

- Viết đúng `server IP:PORT max_conns=N;` bên trong khối `upstream`.
- Xác định `max_conns=0` là không đặt giới hạn active bởi tham số này.
- Nêu rõ sự khác nhau giữa per-worker khi không có `zone` và phạm vi chia sẻ giữa worker khi có `zone`.
- Giải thích vì sao `keepalive` khiến tổng TCP socket active + idle có thể vượt `max_conns`.
- Tự chạy backend thử và đo kết quả với request đồng thời; không tuyên bố một mức RPS cố định từ max_conns.
- Phân biệt tính năng chọn peer, health/failure detection, timeout, rate limit và hàng đợi với giới hạn kết nối upstream.
- Dùng log để biết peer nào được chọn, request thất bại ra sao và độ trễ upstream.
- Đề xuất giới hạn dựa trên số liệu backend, số Nginx instance, độ trễ và concurrency thực tế.

**Ghi nhớ:** `max_conns` là công cụ kiểm soát **số kết nối đang hoạt động đến từng backend từ Nginx**. Để áp dụng gần mức toàn instance, xem xét `zone`; để hiểu số socket thực tế, xem xét `keepalive`; để bảo vệ hệ thống hoàn chỉnh, phối hợp observability, timeouts, rate limits và năng lực xử lý backend.

## 13. Tài liệu tham khảo

- [NGINX ngx_http_upstream_module — server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): định nghĩa peer, `max_conns`, `max_fails` và `fail_timeout`.
- [NGINX ngx_http_upstream_module — zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): vùng nhớ chia sẻ trạng thái giữa worker.
- [NGINX ngx_http_upstream_module — keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): cache kết nối upstream idle.
- [NGINX ngx_http_upstream_module — least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn): lựa chọn upstream theo kết nối active.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_next_upstream` và timeout.
- [NGINX ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): giới hạn kết nối phía client theo key.
- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): giới hạn tốc độ HTTP request.
- [curl manual](https://curl.se/docs/manpage.html): `-i`, `--resolve` và `-w` để kiểm tra request cùng response.
