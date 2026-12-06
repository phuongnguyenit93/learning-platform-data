# Nạp lại cấu hình an toàn và giữ bản cấu hình để quay lui

## 1. Mục tiêu và bối cảnh

Trong chương **Cấu hình** của module **NETWORK_PROXY_NGINX**, chúng ta học cách vận hành Nginx như **web server** và **reverse proxy**, từ virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi giữa proxy với backend. Các cấu hình này thường phải thay đổi khi hệ thống đang có người dùng: thêm máy chủ backend, cập nhật chứng chỉ, chuyển một route hoặc thay chính sách timeout.

Một lỗi cấu hình ở tầng proxy có thể ảnh hưởng nhiều ứng dụng cùng lúc. Vì vậy, mục tiêu của thao tác triển khai không chỉ là “sửa tệp và reload thành công”, mà là **có khả năng kiểm tra, quan sát và quay lui có kiểm soát**.

Sau bài học, bạn có thể:

1. Phân biệt **kiểm tra cú pháp**, **reload**, **restart** và **quay lui (rollback)** của Nginx.
2. Sao lưu cấu hình theo phiên bản trước khi sửa, tính đến `include`, symlink, chứng chỉ và tệp phụ thuộc.
3. Thực hiện quy trình **chụp bản hiện tại → thay đổi → `nginx -t` → reload → kiểm thử → chấp nhận hoặc rollback**.
4. Biết vì sao `nginx -t` thành công chưa chứng minh ứng dụng hoạt động đúng.
5. Phục hồi một bản cấu hình đã lưu, kiểm tra và reload lại khi phát hiện lỗi hành vi sau triển khai.
6. Thiết lập các thói quen giúp triển khai an toàn trên nhiều máy Nginx.

> **Giả định thực hành:** Nginx chạy trên Linux, được quản lý bởi systemd hoặc lệnh `nginx`; bạn có quyền thao tác cấu hình. Đường dẫn `/etc/nginx/nginx.conf` và `/var/log/nginx/error.log` phổ biến nhưng có thể khác giữa bản phân phối và container. Ví dụ dùng tên miền `api.example.test`, IP nội bộ và cổng thử nghiệm, không phải tài nguyên đang hoạt động.

## 2. Hiểu chính xác: test, reload, restart và rollback

| Thao tác | Lệnh minh họa | Điều được thực hiện | Lưu ý |
| --- | --- | --- | --- |
| **Test cấu hình** | `sudo nginx -t` | Phân tích cấu hình, kiểm tra cú pháp/ngữ cảnh và thử mở một số tệp được tham chiếu | Không chứng minh backend sống, route đúng hay TLS được client tin cậy |
| **In cấu hình đã nạp từ tệp** | `sudo nginx -T` | Kiểm tra và in cấu hình trên đĩa cùng các tệp `include` | Có thể chứa bí mật; không phải ảnh chụp bộ nhớ của worker đang phục vụ |
| **Reload** | `sudo nginx -s reload` | Gửi yêu cầu master nạp lại cấu hình và điều phối worker mới/cũ | Phải kiểm tra log và request sau khi gửi; không giả định mọi thay đổi là không gián đoạn tuyệt đối |
| **Reload qua service manager** | `sudo systemctl reload nginx` | Thực thi hành động reload do unit hệ thống định nghĩa | Phụ thuộc cấu hình `ExecReload` của unit; nên test riêng trước |
| **Restart** | `sudo systemctl restart nginx` | Dừng/khởi động lại dịch vụ theo cơ chế service manager | Có thể làm gián đoạn kết nối; khác reload |
| **Rollback** | Khôi phục tệp từ bản đã xác minh, rồi test và reload | Trả hệ thống về cấu hình trước đó | Nginx không có lệnh “undo” tự động cho bản cấu hình đã triển khai |

### 2.1. Điều gì xảy ra khi Nginx reload?

Nginx thường có một **master process** và nhiều **worker process**. Khi nhận tín hiệu reload (thường là `HUP`), master thực hiện quy trình đại ý:

1. Đọc và xác minh cấu hình mới; cố gắng mở các tài nguyên cần thiết như log và socket lắng nghe.
2. Nếu việc áp dụng cấu hình mới khả thi, tạo worker theo cấu hình mới.
3. Yêu cầu worker cũ dừng nhận kết nối mới và xử lý nốt những kết nối đang có trước khi thoát, theo cơ chế graceful shutdown.
4. Nếu master không áp dụng được cấu hình mới, thường tiếp tục phục vụ với cấu hình cũ.

Vì vậy, **reload thường ít gián đoạn hơn restart**, nhưng không bảo đảm mọi kết nối tồn tại vô hạn: kết nối WebSocket/gRPC dài hạn, giới hạn thời gian worker shutdown, thay đổi cổng, socket, TLS và cách tổ chức load balancer đều cần được kiểm thử.

Một lỗi `nginx -t` không có nghĩa Nginx đang chạy đã ngừng phục vụ. Ngược lại, một reload được gửi thành công cũng **không chứng minh** route mới hoặc backend mới hoạt động đúng. Cần tách kiểm tra kỹ thuật cấu hình khỏi kiểm tra hành vi.

### 2.2. Có thể xem cấu hình hiện hành bằng cách nào?

Các lệnh:

```bash
sudo nginx -t
sudo nginx -T
nginx -V
```

`nginx -V` hiển thị phiên bản và một số tham số build như đường dẫn cấu hình mặc định. `nginx -T` đọc **các tệp trên đĩa tại thời điểm chạy lệnh** và in cấu hình sau khi xử lý các tệp được include. Nếu ai đó đã sửa tệp mà chưa reload, kết quả `nginx -T` có thể **khác** cấu hình mà các worker đang sử dụng. Vì vậy, bản sao tệp vừa chụp không mặc nhiên là “known good”; muốn tin cậy phải gắn với một bản phát hành đã qua kiểm thử và biết đã được áp dụng trước đó.

## 3. Xác định phạm vi cần sao lưu trước khi sửa

Cấu hình Nginx có thể trải trên nhiều tệp:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   ├── api.conf
│   └── static.conf
├── sites-available/
│   └── api.example.test
├── sites-enabled/
│   └── api.example.test -> ../sites-available/api.example.test
└── snippets/
    └── proxy-common.conf
```

Đây chỉ là **một cách bố trí**. Các bản phân phối có thể không có `sites-available` hoặc `sites-enabled`; có nơi dùng duy nhất `conf.d`.

Ví dụ:

```nginx
# Trong ngữ cảnh http của nginx.conf
include /etc/nginx/conf.d/*.conf;
include /etc/nginx/sites-enabled/*;
```

Một thay đổi trong `api.conf` có thể còn phụ thuộc các snippet `include` khác. Nếu sao lưu duy nhất `nginx.conf`, khi rollback bạn có thể **không lấy lại được** các route, upstream, hạn mức hoặc virtual host đã đổi.

Ngoài các tệp dưới `/etc/nginx`, hãy xác định thêm phụ thuộc:

- **Chứng chỉ và private key TLS:** có thể nằm tại `/etc/letsencrypt`, kho secrets, volume được mount hoặc đường dẫn riêng. Backup phải xử lý an toàn; không đưa khóa bí mật vào kho Git hoặc bản sao không mã hóa công khai.
- **Mật khẩu HTTP Basic Auth, map, GeoIP, các tệp tham chiếu qua directive:** thường nằm ngoài cây cấu hình chính.
- **Dynamic module** và phiên bản Nginx: cấu hình sử dụng một module nhưng phiên bản được khôi phục không còn module thì vẫn thất bại.
- **Hạ tầng phía sau:** DNS, firewall, IP/port upstream, Kubernetes Service, backend và chứng chỉ ngoài máy đều có thể thay đổi độc lập.
- **Liên kết tượng trưng (symlink):** phải hiểu chúng trỏ tới đâu; sao chép mỗi symlink không nhất thiết sao chép đích bên ngoài thư mục đã chọn.

Mục tiêu của bản sao lưu là có **tập tài nguyên đủ để phục hồi hành vi**, đồng thời biết rõ các thành phần ngoại vi phải được phục hồi theo cơ chế riêng.

### 3.1. Ghi nhận phiên bản và quyền sở hữu thay đổi

Trước mỗi lần triển khai, nên ghi:

| Thông tin | Giá trị ví dụ |
| --- | --- |
| Tên thay đổi | `nginx-api-timeout-20261206` |
| Mục đích | Tăng `proxy_read_timeout` cho API báo cáo |
| Máy/instance ảnh hưởng | `edge-01`, `edge-02` |
| Bản đang phục vụ | Git commit hoặc release ID đã xác minh |
| Bản dự kiến triển khai | Commit hoặc release ID mới |
| Tệp liên quan | `conf.d/api.conf`, `snippets/proxy-common.conf` |
| Cách kiểm tra | `nginx -t`, health endpoint, API thật, error log |
| Điều kiện rollback | Tăng 5xx, timeout, sai route, TLS/mTLS lỗi |
| Người chịu trách nhiệm | Vai trò vận hành được phân công |

Thông tin này giúp phân biệt lỗi phát sinh do thay đổi Nginx với lỗi backend vốn đã tồn tại.

## 4. Sao lưu cấu hình trước khi sửa

### 4.1. Cách nhanh: tạo bản snapshot toàn bộ cây `/etc/nginx`

Ví dụ Linux với GNU `tar`:

```bash
# Tạo nơi lưu trữ chỉ root được truy cập.
sudo install -d -m 0700 /var/backups/nginx

# Đặt tên snapshot theo thời điểm UTC.
backup_file="/var/backups/nginx/nginx-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"

# Lưu cả cấu trúc tệp, quyền sở hữu và symlink dưới /etc/nginx.
sudo tar -czpf "$backup_file" -C /etc nginx

# Kiểm tra archive có thể đọc được.
sudo tar -tzf "$backup_file" >/dev/null
```

Lệnh trên đóng gói **cây `/etc/nginx`**, bao gồm symlink dưới cây đó; nó không tự đi theo mọi symlink ra ngoài và không tự sao lưu tệp TLS, secrets hoặc module nằm nơi khác.

Vì các tệp cấu hình đôi khi chứa secret, nên lưu file backup trong thư mục hạn chế quyền, áp dụng chính sách lưu giữ/xóa theo yêu cầu tổ chức, và **không tải công khai** archive. Nếu hệ thống có tệp bên ngoài `/etc/nginx`, hãy sao lưu riêng bằng quy trình quản lý secrets/volume phù hợp.

Lệnh `tar -tzf` xác nhận archive đọc và giải nén được về mặt cấu trúc; nó **không** chứng minh bản sao đã chứa đủ mọi phụ thuộc hay có thể phục hồi hệ thống.

### 4.2. Vì sao nên giữ cả phiên bản trong Git?

Git phù hợp để theo dõi **cấu hình văn bản không chứa bí mật**:

- Xem bản diff trước khi triển khai: thêm `upstream`, đổi `server_name`, sửa `location`, rewrite hay timeout.
- Gắn thay đổi với commit/review; quay lại commit trước để tạo một bản triển khai mới.
- Biết chính xác phiên bản nào đã được thử nghiệm và đang chạy ở từng instance.

Git **không thay thế backup vận hành**: bí mật TLS không nên commit; tệp có thể được sinh từ template; môi trường thực tế có symlink, module và phụ thuộc ngoài Git. Một mô hình tốt là **Git làm nguồn cấu hình chuẩn**, hệ thống triển khai dựng ra tệp thực tế và giữ snapshot có thể khôi phục ngay.

### 4.3. Tránh gán nhãn “known good” quá sớm

Nếu có thay đổi tệp trên đĩa từ trước mà chưa reload, snapshot vừa chụp có thể chứa cấu hình **chưa bao giờ chạy thành công**. Khi đó:

1. Xác định release/commit mà hệ thống đã áp dụng gần nhất.
2. Đối chiếu với tệp đang có trên đĩa.
3. Đánh dấu snapshot vừa chụp là **pre-change disk backup**; đánh dấu bản đã kiểm thử và áp dụng thành công là **known-good release**.

Rollback nên ưu tiên **known-good release** và các phụ thuộc đã xác minh, thay vì chỉ dựa vào thời gian tạo archive.

## 5. Quy trình triển khai an toàn theo từng bước

```mermaid
flowchart TD
    A["Xác định phiên bản đang phục vụ và phạm vi đổi"] --> B["Lưu snapshot + release ID"]
    B --> C["Chỉnh sửa hoặc triển khai bản mới"]
    C --> D["Kiểm tra bằng nginx -t"]
    D -->|Fail| E["Không reload; sửa hoặc phục hồi tệp"]
    E --> D
    D -->|Pass| F["Gửi yêu cầu reload"]
    F --> G["Kiểm tra master/worker, log, health và luồng thật"]
    G -->|Ổn định| H["Ghi nhận phiên bản triển khai thành công"]
    G -->|Lỗi| I["Phục hồi known-good config và phụ thuộc"]
    I --> J["nginx -t + reload + kiểm thử lại"]
```

Quy trình này tách **ba cổng kiểm tra**: trước reload, sau reload và sau khi ứng dụng chịu lưu lượng thực.

### Bước 1. Ghi nhận trạng thái trước thay đổi

```bash
# Kiểm tra Nginx đang hoạt động.
sudo systemctl status nginx --no-pager

# Xem những worker đang chạy.
ps -eo pid,ppid,cmd | grep '[n]ginx:'

# Xác định cấu hình trên đĩa đang tham chiếu các tệp nào.
sudo nginx -T
```

Tại thời điểm này, **không suy ra mọi thứ in bởi `nginx -T` đều đang phục vụ** nếu trước đó đã có thay đổi chưa reload. Nếu đang dùng container không có systemd, quan sát tiến trình và log theo cách quản trị container.

### Bước 2. Sao lưu trước khi chạm vào tệp

Tạo snapshot như phần 4, lưu tên archive và release/commit tương ứng trong nhật ký triển khai. Nếu là nhiều instance, mỗi instance nên được xác nhận có snapshot/release khôi phục phù hợp với cấu hình của chính nó.

### Bước 3. Sửa một thay đổi có phạm vi rõ ràng

Ví dụ `server` đang proxy API:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Yêu cầu mới là backend tạo báo cáo chậm hơn và cần tăng `proxy_read_timeout` từ `30s` lên `60s`. Diff mong muốn:

```diff
 location /api/ {
     proxy_pass http://127.0.0.1:9000;
     proxy_connect_timeout 3s;
-    proxy_read_timeout 30s;
+    proxy_read_timeout 60s;
 }
```

Hãy giới hạn thay đổi vào đúng yêu cầu; việc đồng thời đổi TLS, host, rewrite, retry và timeout khiến khó truy nguyên khi có sự cố.

`proxy_read_timeout` giới hạn khoảng **thời gian giữa các lần đọc liên tiếp từ upstream**, không phải tổng ngân sách thời gian xử lý một request. Việc tăng timeout cần được phối hợp với timeout của load balancer phía trước, gateway, service mesh, client và backend. Nếu API đang thực hiện công việc dài, cân nhắc thiết kế tác vụ bất đồng bộ thay vì chỉ tăng timeout ở mọi tầng.

### Bước 4. Kiểm tra trước khi áp dụng

```bash
sudo nginx -t
```

Nếu cần chỉ định đường dẫn tệp chính:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
```

Dạng thông báo thành công thường có các cụm:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

Nếu lệnh trả về exit code khác 0 hoặc có thông báo lỗi, **không reload**. Sửa lỗi hoặc hoàn nguyên các thay đổi trong tệp cho đến khi kiểm tra đạt.

Những lỗi mà `nginx -t` có thể tìm thấy:

- Thiếu dấu `;`, lệch `{ }`, sai tham số, đặt directive sai context.
- Directive/module không tồn tại hoặc module động chưa nạp được.
- Một số lỗi đường dẫn, chứng chỉ/khóa hoặc tài nguyên cần mở trong quá trình đọc cấu hình.
- Một số xung đột cấu hình được Nginx báo khi khởi tạo.

Các vấn đề mà `nginx -t` **không bảo đảm phát hiện**:

- `proxy_pass` trỏ đúng tên máy chủ nhưng backend chưa mở cổng.
- Route có lỗi logic: `/api/users` bị rewrite thành `/users` ngoài ý định.
- TLS certificate sai tên miền/không được client tin cậy, hết hạn vào thời điểm khác.
- Sai policy xác thực/ủy quyền, rate limit, CORS, cache dữ liệu cá nhân.
- Timeout, lỗi gRPC/WebSocket khi qua nhiều hop.
- Mất kết nối khi một worker cũ chấm dứt trong giai đoạn graceful shutdown.

### Bước 5. Reload và theo dõi

Trên máy Nginx chạy bình thường:

```bash
sudo nginx -s reload
```

Hoặc nếu Nginx được quản lý bằng systemd:

```bash
sudo systemctl reload nginx
```

Hãy chọn **một** cơ chế vận hành nhất quán với môi trường. `nginx -s reload` gửi tín hiệu đến master theo cấu hình PID và môi trường chạy; `systemctl reload nginx` gọi hành động reload trong unit file. Nên biết unit thực sự thực hiện những lệnh gì, đặc biệt ở môi trường tùy biến.

Sau đó quan sát:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/error.log
ps -eo pid,ppid,cmd | grep '[n]ginx:'
```

Thông báo “reload command submitted” không phải bằng chứng mọi worker mới đã phục vụ thành công. Theo dõi log và gửi request kiểm thử trước khi đánh dấu hoàn tất.

### Bước 6. Smoke test và quan sát sau reload

Thử đúng virtual host và route. Với ví dụ HTTP port `8080`:

```bash
# Dùng header Host để kiểm tra đúng virtual host trên máy cục bộ.
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health
```

Cần kiểm tra ít nhất:

1. **Edge:** cổng, TLS (nếu dùng), virtual host, status code, header và route.
2. **Backend:** request thực sự đến ứng dụng, URI và Host đúng, phản hồi có nội dung/kết quả hợp lệ.
3. **Hành vi đặc biệt:** WebSocket upgrade, gRPC, cache, giới hạn tốc độ, xác thực nếu thay đổi ảnh hưởng các chức năng này.
4. **Quan sát:** tỷ lệ 4xx/5xx, latency, timeout, upstream connect/read errors, lượng kết nối và resource.
5. **Lộ trình thật:** nếu có CDN/LB hoặc nhiều proxy, thử từ đường đi bên ngoài để tránh bỏ sót lỗi ở tầng trước.

Đối với HTTPS, có thể dùng `curl --resolve` để kiểm tra hostname, SNI và địa chỉ cụ thể mà vẫn xác minh chứng chỉ:

```bash
curl -i \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/api/health
```

Lệnh HTTPS này chỉ áp dụng khi virtual host có listener `443 ssl` và chứng chỉ hợp lệ cho `api.example.test`. Dùng `--resolve` để chỉ định IP kiểm thử; tránh dùng `-k` như cách “sửa” lỗi chứng chỉ trong vận hành thật.

Nếu sau reload xuất hiện lỗi, hãy xác định trước **lỗi Nginx không nhận config**, **lỗi kết nối upstream**, hay **lỗi hành vi do cấu hình mới**. Hai loại sau có thể xảy ra ngay cả khi cả `nginx -t` và reload đều thành công.

## 6. Quay lui: khôi phục bản đã biết tốt và reload lại

Rollback nghĩa là **đưa toàn bộ cấu hình liên quan về bản đã xác minh**, không phải chỉ gửi `nginx -s reload` một lần nữa. Reload chỉ đọc nội dung tệp đang có; nếu tệp vẫn là cấu hình lỗi, reload sẽ thử áp dụng lỗi đó lần nữa.

### 6.1. Trường hợp mới sửa tệp nhưng chưa reload

Nếu `nginx -t` báo lỗi và bạn chưa reload:

- Worker cũ thường vẫn đang phục vụ bằng cấu hình đã nạp trước đó.
- Khôi phục tệp về phiên bản mong muốn từ Git/snapshot.
- Chạy lại `nginx -t` để đảm bảo cấu hình trên đĩa hợp lệ.
- **Không restart dịch vụ** chỉ để sửa lỗi cú pháp trong tệp chưa được áp dụng.

Vẫn nên kiểm tra các thay đổi file ngoài Nginx như certificate/secret để tránh tình huống worker cũ đang chạy nhưng lần reload tiếp theo sẽ thất bại.

### 6.2. Trường hợp reload thành công nhưng API lỗi

Giả sử `proxy_read_timeout` mới không phù hợp hoặc một route mới làm thay đổi URI. Ta cần phục hồi cấu hình cũ, sau đó test và reload để master tạo lại worker với cấu hình đã biết tốt.

Ví dụ **chỉ để thực hành trên hệ thống Linux dùng GNU tar và rsync**; bạn cần chọn đúng file archive đã tạo trong phần 4, thực hiện dưới quyền người quản trị và xác nhận không có thay đổi đồng thời từ người khác.

```bash
# Thay tên tệp bằng archive known-good bạn đã xác minh.
backup_file="/var/backups/nginx/nginx-20261206T060000Z.tar.gz"

# Giải nén vào thư mục staging hạn chế quyền, không đè trực tiếp.
restore_dir="/var/backups/nginx/restore-$(date -u +%Y%m%dT%H%M%SZ)"
sudo install -d -m 0700 "$restore_dir"
sudo tar -xzpf "$backup_file" -C "$restore_dir"

# Xem trước các thay đổi nếu phục hồi chính xác cây /etc/nginx.
sudo rsync -ani --delete "$restore_dir/nginx/" /etc/nginx/

# CHỈ SAU KHI kiểm tra danh sách tệp, áp dụng bản đã chọn.
sudo rsync -a --delete "$restore_dir/nginx/" /etc/nginx/

# Kiểm tra cấu hình phục hồi trước khi yêu cầu áp dụng.
sudo nginx -t

# Chỉ khi lệnh trên thành công mới reload.
sudo nginx -s reload
```

**Giới hạn và điều kiện an toàn của ví dụ:**

- `rsync --delete` sẽ xóa trong `/etc/nginx` những tệp không có trong snapshot. Điều này giúp khôi phục trạng thái chính xác nhưng có thể xóa thay đổi mới của người khác; chỉ dùng khi bạn có quyền sở hữu phạm vi này và đã xem `--dry-run`. Có thể cần cơ chế quản lý phát hành hoặc rollback từ Git thay cho sao chép thủ công.
- Nếu chứng chỉ, secret hoặc file include nằm **ngoài** `/etc/nginx`, cần phục hồi theo quy trình tương ứng. Không khôi phục private key một cách tùy tiện hoặc ghi đè chứng chỉ đang được tự động gia hạn.
- Sau khi áp dụng rollback, nếu `nginx -t` thất bại, **không reload**, hãy kiểm tra phụ thuộc và sửa đến khi hợp lệ. Không tự động coi archive cũ chắc chắn có thể chạy trên Nginx/module/version hiện tại.
- `sudo nginx -s reload` có thể là lệnh vận hành phù hợp cho dịch vụ thông thường; với systemd có cơ chế quản lý đặc thù, dùng lệnh reload đã được đội vận hành chuẩn hóa.
- Nếu bạn đang dùng config được sinh bởi Kubernetes/operator/automation, phải **rollback nguồn khai báo hoặc release**; sửa file cục bộ bằng tay có thể bị controller ghi đè ngay.

### 6.3. Kiểm thử sau rollback

Giống bước triển khai:

```bash
sudo nginx -t
sudo tail -n 100 /var/log/nginx/error.log
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health
```

Xác minh route, backend, mã response, error rate và latency đã trở lại mức chấp nhận được. Đánh dấu incident/đợt triển khai đã rollback và lưu lại nguyên nhân để sửa trong một bản mới.

### 6.4. Nếu reload mới bị Nginx từ chối thì sao?

Khi master không chấp nhận cấu hình mới, Nginx **thông thường tiếp tục dùng cấu hình cũ**. Tuy nhiên, tệp trên đĩa vẫn có thể đang sai. Vì vậy:

1. Kiểm tra log của master để xác nhận reload bị từ chối, thay vì giả định.
2. Khôi phục tệp trên đĩa hoặc sửa lỗi.
3. Chạy `nginx -t` và thử reload khi đã hợp lệ.
4. Kiểm tra request thật.

Nếu có thay đổi khác đồng thời, việc “tự động rollback tất cả” có thể ghi đè triển khai hợp lệ khác. Luôn đối chiếu release ID và phạm vi thay đổi.

## 7. Giữ bản cấu hình có thể quay lui lâu dài

Sao lưu tạm thời chỉ là bước đầu. Một quy trình phát hành an toàn thường tổ chức:

```text
repository/
├── nginx/
│   ├── nginx.conf
│   ├── conf.d/
│   │   └── api.conf
│   └── snippets/
│       └── proxy-common.conf
└── deployment/
    └── metadata/        # release ID, thay đổi, kết quả kiểm tra
```

Nếu dùng cơ chế release theo thư mục:

```text
/opt/nginx-config/
├── releases/
│   ├── release-101/
│   └── release-102/
└── current -> releases/release-102
```

Có thể triển khai từ `current` hoặc sao chép release ra `/etc/nginx` bằng công cụ triển khai. **Việc đổi symlink không làm Nginx tự reload**; các `include` và đường dẫn file tham chiếu vẫn phải chính xác. Nếu muốn đổi symlink một cách an toàn, hệ thống triển khai cần phối hợp thao tác chuyển tham chiếu, kiểm tra, reload, xác nhận phiên bản và rollback; không nên chỉ sửa `current` thủ công rồi cho rằng hệ thống đã cập nhật.

Một chính sách giữ bản hợp lý:

- Giữ **ít nhất một bản known-good** và một bản vừa triển khai; tùy mức độ rủi ro có thể giữ thêm lịch sử.
- Ghi release ID, checksum/manifest, người/đơn vị triển khai, thời điểm, kết quả test và vị trí snapshot.
- Sao lưu riêng bí mật với quyền truy cập và chính sách mã hóa phù hợp.
- Thực hành **khôi phục thử** trong môi trường kiểm thử; một archive chưa từng phục hồi chưa đủ chứng minh khả năng rollback.
- Quy định thời gian lưu trữ và xóa an toàn để tránh tích tụ bản sao chứa thông tin nhạy cảm.

Không đặt trực tiếp các khóa private TLS trong Git. Nếu tệp cấu hình có token/password hoặc URL chứa thông tin bí mật, làm sạch trước khi gửi diff/log cho người khác.

## 8. Nhiều instance: triển khai cuốn chiếu để giới hạn ảnh hưởng

Hệ thống reverse proxy có thể có các máy `edge-01`, `edge-02` đứng sau load balancer. Nếu cập nhật cả hai cùng lúc, một lỗi `location` có thể làm hỏng toàn bộ lưu lượng. Triển khai **rolling** hoặc **canary** giúp giới hạn phạm vi ảnh hưởng:

```mermaid
flowchart LR
    LB["Load balancer"] --> A["edge-01: bản mới"]
    LB --> B["edge-02: bản cũ"]
    A --> BA["API backends"]
    B --> BA
```

Trình tự gợi ý:

1. Đảm bảo các instance có bản known-good và bộ test tương đương.
2. Rút hoặc giảm lưu lượng trên một instance nếu load balancer/quy trình cho phép; snapshot và triển khai trên instance đó.
3. `nginx -t`, reload, smoke test trực tiếp instance và quan sát một phần traffic thật.
4. Khi đạt tiêu chí, triển khai instance tiếp theo.
5. Nếu có lỗi, dừng rollout, rollback instance đã thay đổi; để các instance khác tiếp tục phục vụ với bản đã biết tốt.

Với TCP dài hạn, WebSocket/gRPC, có thể phải tính đến cách load balancer drain connection và thời gian worker graceful shutdown. Thao tác rút traffic không đồng nghĩa mọi kết nối cũ đã đóng ngay.

Nếu cấu hình được phân phối bởi công cụ automation, đảm bảo tất cả các instance triển khai đúng cùng release; tránh tình trạng “cùng tên tệp nhưng nội dung khác nhau”. Các hệ thống Kubernetes Ingress Controller/API Gateway/Service Mesh có thể sinh hoặc quản lý Nginx config tự động; lúc đó cần dùng **cơ chế rollback của controller/nguồn khai báo**.

## 9. Cảnh báo quan trọng theo nhóm thay đổi

### 9.1. TLS/HTTPS và chứng chỉ

Đổi `ssl_certificate` hoặc `ssl_certificate_key` cần xác minh cặp khóa/chứng chỉ, quyền đọc, tên miền, chuỗi tin cậy và thời hạn. `nginx -t` giúp phát hiện một số lỗi tệp/chứng chỉ nhưng không thay thế kiểm tra TLS từ client. Sau reload:

```bash
curl -I --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/
```

Nếu dùng cơ chế gia hạn chứng chỉ tự động, phối hợp với công cụ đó; rollback cấu hình không nhất thiết đòi khôi phục một chứng chỉ đã hết hạn.

### 9.2. Reverse proxy và rewrite

Thay `proxy_pass` có/không có dấu `/` ở cuối URL upstream có thể thay đổi URI backend nhận được. Ví dụ:

```nginx
location /api/ {
    # Backend nhận /api/orders:
    proxy_pass http://127.0.0.1:9000;
}
```

Nếu đổi thành `proxy_pass http://127.0.0.1:9000/;`, trong trường hợp prefix `location` thông thường Nginx có thể thay `/api/` bằng `/`, backend nhận `/orders`. `nginx -t` vẫn thành công dù logic sai. Phải kiểm tra endpoint thật.

### 9.3. WebSocket và gRPC

WebSocket thường cần header `Upgrade`/`Connection`, hỗ trợ HTTP/1.1 phù hợp và timeout không làm rớt kết nối hợp lệ. gRPC cần cấu hình giao thức đúng (`grpc_pass`, HTTP/2 hoặc các cơ chế giao thức hỗ trợ tùy hệ thống). Kiểm thử chỉ bằng `curl /health` sẽ không bao phủ luồng WebSocket/gRPC dài hạn.

### 9.4. Cache, rate limiting và bảo mật

Cấu hình `proxy_cache`, `proxy_cache_key`, `limit_req`, `allow`/`deny` hoặc các chính sách xác thực có thể hợp lệ về cú pháp nhưng gây rò rỉ dữ liệu cá nhân, khóa nhầm khách hàng hoặc giới hạn sai IP. Khi rollback, trạng thái cache, thống kê giới hạn và các hệ thống lưu trạng thái bên ngoài **không tự trở về thời điểm trước**. Cần đánh giá riêng hệ quả của dữ liệu đã cache và request đã xử lý.

### 9.5. Logging và khả năng chẩn đoán

Nếu thay `access_log`, `error_log` hoặc `log_format`, có thể làm mất trường quan trọng như upstream status hoặc request ID. Khi deploy, nên theo dõi tỷ lệ 502/503/504, `$upstream_response_time`, `$request_time`, địa chỉ upstream và lỗi kết nối. Không bật ghi toàn bộ cookie, header chứa token hay body nhạy cảm để debug một cách tùy tiện.

## 10. Các tình huống sự cố và cách xử lý

| Hiện tượng sau thay đổi | Giải thích khả dĩ | Hành động đầu tiên |
| --- | --- | --- |
| `nginx -t` báo thiếu `;` hoặc `}` | Lỗi cú pháp | Sửa tệp, kiểm tra lại; chưa reload |
| `nginx -t` báo `directive is not allowed here` | Directive sai context | Di chuyển vào `http`/`server`/`location` phù hợp |
| `nginx -t` thành công nhưng reload báo lỗi | Master không áp dụng được tài nguyên/cấu hình tại thời điểm reload; sai PID hoặc môi trường khác | Xem error log/master, xác minh lệnh trỏ đúng instance |
| Reload thành công, toàn bộ `/api/` trả 404 | Sai host/path/rewrite/backend route | So sánh routing từng hop, rollback nếu ảnh hưởng |
| 502 hoặc 504 tăng | Upstream không khả dụng, sai port/protocol, timeout, lỗi TLS đến backend | Xem upstream log, health, timeout; rollback theo ngưỡng |
| HTTPS thất bại sau đổi cert | Sai chain/SNI/cặp cert-key, quyền/đường dẫn, tên miền | Kiểm tra TLS bằng hostname thật, phục hồi cấu hình phù hợp |
| Lỗi chỉ ở một máy edge | Các instance chạy khác release hoặc phụ thuộc khác nhau | Rút máy lỗi khỏi LB, đối chiếu release/snapshot |
| Sau rollback vẫn lỗi | Phụ thuộc ngoài config không được phục hồi; cache/state/backend đã thay đổi | Kiểm tra toàn bộ dependency và hành vi thực tế |
| Worker cũ tồn tại lâu sau reload | Đang xử lý kết nối dài hoặc bị điều chỉnh graceful shutdown | Kiểm tra thời gian kết nối, `worker_shutdown_timeout` (nếu dùng) và log |

**Không nên nhầm ba loại lỗi:**

- **Cấu hình không parse được:** thường chặn trước reload bằng `nginx -t`.
- **Nạp cấu hình không thành công:** xem log master và điều kiện môi trường/permission/sockets.
- **Cấu hình được nạp nhưng hành vi sai:** phát hiện bằng smoke test, telemetry và kiểm thử nghiệp vụ; cần rollback thật sự nếu ảnh hưởng người dùng.

## 11. Thực hành trên môi trường lab

Bài tập dưới đây giúp bạn thử đầy đủ một vòng thay đổi–kiểm tra–quay lui. Dùng **máy/container lab** có quyền sửa cấu hình, không thao tác trực tiếp lên môi trường sản xuất khi chưa có quy trình triển khai.

### Chuẩn bị

Tạo một virtual host thử nghiệm ở đúng context HTTP mà bản cài Nginx của bạn hỗ trợ (ví dụ một tệp trong `conf.d` nếu `nginx.conf` đã include thư mục ấy):

```nginx
server {
    listen 8080;
    server_name localhost;

    location = /health {
        default_type text/plain;
        return 200 "version=1\n";
    }
}
```

Kiểm tra:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

Kết quả kỳ vọng: HTTP 200, nội dung `version=1`.

### Bài tập A: tạo bản sao lưu

1. Tạo snapshot archive như phần 4, ghi lại tên file.
2. Kiểm tra file archive đọc được bằng `tar -tzf`.
3. Ghi chú tệp `include`, symlink và đường dẫn TLS/secrets nằm ngoài snapshot (nếu có).

**Câu hỏi:** Vì sao chỉ sao lưu `nginx.conf` có thể không đủ để quay lui?

**Đáp án:** `nginx.conf` thường include tệp virtual host/upstream/snippet khác. Nếu các tệp đó đã thay đổi, khôi phục riêng tệp chính vẫn để lại cấu hình mới.

### Bài tập B: áp dụng một thay đổi hợp lệ

Thay `return 200 "version=1\n";` bằng `return 200 "version=2\n";`; sau đó:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

Kết quả kỳ vọng: HTTP 200 và nội dung `version=2`. Lúc này bạn có một ví dụ **cấu hình hợp lệ, reload thành công và hành vi đã đổi**.

### Bài tập C: thử lỗi cú pháp trước reload

Trong lab, tạm bỏ dấu `;` ở cuối `return`, chạy:

```bash
sudo nginx -t
```

Kết quả kỳ vọng: kiểm tra thất bại. **Không reload khi chưa sửa lỗi**. Thêm lại `;` và chạy `nginx -t` để xác nhận đã sửa xong.

**Câu hỏi:** Nếu một người dùng vẫn nhận `version=2` khi tệp trên đĩa đang có lỗi cú pháp, có mâu thuẫn không?

**Đáp án:** Không. Worker có thể vẫn đang phục vụ bằng cấu hình cũ được nạp thành công trước đó. Nội dung trên đĩa và cấu hình đang chạy có thể khác nhau.

### Bài tập D: rollback bản đã đổi

Sau khi đã sửa lỗi cú pháp ở bài C, khôi phục tệp từ snapshot tạo ở bài A (hoặc triển khai lại release đã xác nhận), thực hiện:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

Nếu snapshot đúng thời điểm, kết quả phải quay về `version=1`. Ghi lại snapshot, thao tác, kết quả lệnh kiểm tra và response để tạo **bằng chứng rollback**.

### Bài tập E: tự trả lời

1. Reload khác restart ở điểm nào liên quan tới worker và kết nối đang mở?
2. Có thể đánh dấu một snapshot là “known good” chỉ vì `tar` tạo file thành công không?
3. Tại sao phải smoke test sau `nginx -t` và sau reload?
4. Tệp cấu hình Nginx được sinh bởi Ingress Controller; cần rollback ở lớp nào?
5. Nếu rollback file cấu hình nhưng dữ liệu cũ vẫn xuất hiện vì cache, có nên coi rollback thất bại toàn bộ không? Cần kiểm tra thành phần nào?

**Gợi ý đáp án:** (1) reload cố gắng thay worker trong khi worker cũ hoàn tất kết nối, restart khởi động lại dịch vụ; (2) không, cần xác nhận bản từng chạy và cả phụ thuộc; (3) parser không kiểm tra được hành vi backend, route, TLS, traffic thực; (4) nguồn khai báo/controller hoặc cơ chế phát hành tương ứng; (5) cần phân biệt thay đổi cấu hình đã khôi phục với trạng thái cache/state được giữ riêng.

## 12. Checklist triển khai và quay lui

Trước khi đổi cấu hình:

- [ ] Xác định đúng instance, đường dẫn config, sơ đồ `include` và release đang phục vụ.
- [ ] Sao lưu phiên bản được chọn, giữ quyền truy cập an toàn cho chứng chỉ và secret.
- [ ] Có diff/thay đổi cụ thể, kết quả baseline và tiêu chí rollback.
- [ ] Xác định các phụ thuộc ngoài thư mục cấu hình.

Trước khi reload:

- [ ] Chạy `nginx -t` thành công trên chính môi trường triển khai.
- [ ] Kiểm tra những đường dẫn, tham số và module liên quan.
- [ ] Nếu có nhiều instance, áp dụng canary/rolling theo chiến lược lưu lượng.

Sau reload:

- [ ] Xem log master/worker, xác nhận dịch vụ đang nhận request.
- [ ] Thử virtual host, host/path, upstream và các chức năng có liên quan.
- [ ] Theo dõi 4xx/5xx, timeout và latency trong một cửa sổ quan sát phù hợp.
- [ ] Ghi nhận release triển khai thành công hoặc điều kiện kích hoạt rollback.

Khi rollback:

- [ ] Chọn **known-good release/snapshot** đúng phạm vi và thời điểm.
- [ ] Kiểm tra trước thay đổi file, nhất là thao tác có `--delete`.
- [ ] Phục hồi các file/phụ thuộc cần thiết, chạy `nginx -t` rồi mới reload.
- [ ] Smoke test lại và xác nhận hệ thống đã hồi phục; cập nhật nhật ký sự cố.

---

### Ghi nhớ

**Reload Nginx là bước áp dụng cấu hình, không phải cơ chế lưu phiên bản hay quay lui.** Một quy trình an toàn phải giữ được bản cấu hình đã biết tốt, biết chính xác những tệp và phụ thuộc nào đã đổi, dùng `nginx -t` làm cổng kiểm tra trước reload, rồi kiểm thử request và giám sát sau reload. Khi phát hiện lỗi hành vi, cần **phục hồi tệp/release phù hợp, kiểm tra và reload lại**, đồng thời đối chiếu kết quả thực tế ở backend. Nhờ vậy, việc vận hành virtual host, reverse proxy, upstream, TLS và các tính năng Nginx khác có thể thay đổi có kiểm soát, truy nguyên được và phục hồi được.
