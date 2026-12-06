# Người dùng chạy master, worker và quyền truy cập tệp

Nginx có thể nhận yêu cầu HTTP thành công nhưng vẫn không đọc được tệp tĩnh, ghi cache, mở log hoặc kết nối đến Unix socket của backend. Nguyên nhân thường nằm ở **danh tính tiến trình thực sự thực hiện thao tác** và **quyền trên từng thành phần của đường dẫn**, không đơn thuần ở việc Nginx đã khởi động được hay chưa.

Trong module **NETWORK_PROXY_NGINX**, kiến thức này là nền tảng khi cấu hình web server và reverse proxy với virtual host, location, upstream, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging. Bài học tập trung vào triển khai Nginx trên hệ điều hành kiểu Unix/Linux. Tên tài khoản, đường dẫn và cấu hình dịch vụ có thể khác nhau giữa các bản phân phối; cần kiểm tra môi trường đang chạy trước khi áp dụng lệnh.

Sau bài học, bạn có thể:

- Xác định người dùng chạy tiến trình **master**, **worker** và tác động của directive `user`.
- Giải thích vì sao master có thể chạy với quyền `root` nhưng worker vẫn bị từ chối đọc tệp hoặc kết nối Unix socket.
- Cấp đúng quyền cho thư mục web, khóa TLS, log, cache, tệp tạm và socket backend theo nguyên tắc đặc quyền tối thiểu.
- Kiểm tra lỗi `Permission denied` bằng quyền hệ thống tệp, danh tính thực tế của worker, systemd và các chính sách bảo mật bổ sung.
- Tổ chức một phiên bản Nginx chạy không dùng root khi môi trường cho phép.

## 1. Master và worker thực sự chạy với danh tính nào?

### 1.1. Mô hình tiến trình

Ở chế độ vận hành thông thường, Nginx có một tiến trình **master** điều phối và nhiều tiến trình **worker** xử lý kết nối. Master đọc cấu hình, tạo worker, nhận tín hiệu điều khiển và quản lý thao tác khởi động hoặc nạp lại cấu hình. Worker nhận yêu cầu, phục vụ nội dung tĩnh, giao tiếp backend và thực thi I/O liên quan tới request.

~~~mermaid
flowchart TD
    A["systemd / lệnh khởi động"] --> B["Nginx master"]
    B --> C["Nginx worker 1"]
    B --> D["Nginx worker 2"]
    B --> E["Các worker khác"]
    C --> F["Đọc tệp web, xử lý HTTP"]
    D --> G["Kết nối upstream, ghi tệp tạm/cache"]
    E --> H["Đọc/ghi socket và tạo response"]
    B --> I["Reload, mở lại log, quản lý worker"]
~~~

Khi Nginx được khởi động theo mô hình phổ biến trên Linux bằng dịch vụ có đặc quyền:

- **Master** thường có UID 0 (`root`), cần thiết cho một số thao tác khởi tạo hoặc quản trị, chẳng hạn mở cổng đặc quyền trong môi trường yêu cầu, nạp khóa TLS và quản lý worker.
- **Worker** được master chuyển sang người dùng ít đặc quyền, thường là `nginx` hoặc `www-data` tùy gói cài đặt.
- Worker thường không cần quyền root để phục vụ file, proxy HTTP hay ghi dữ liệu vào thư mục đã được cấp quyền.

Đây là một mô hình **phổ biến**, không phải quy tắc bắt buộc. Với container hoặc systemd unit chạy toàn bộ dịch vụ dưới một tài khoản thường, **cả master và worker có thể không phải root**.

### 1.2. Cấu hình directive `user`

Directive `user` được đặt ở **ngữ cảnh chính (main)** của cấu hình Nginx, bên ngoài `events`, `http`, `server` và `location`:

~~~nginx
user nginx nginx;
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        server_name example.test;

        location / {
            root /srv/www/site;
            index index.html;
        }
    }
}
~~~

Cú pháp `user nginx nginx;` có nghĩa: khi master có đủ đặc quyền, worker sẽ chạy với **UID của tài khoản `nginx`** và **GID của nhóm `nginx`**. Nếu bỏ tên nhóm, Nginx mặc định dùng nhóm có tên tương ứng với người dùng được chỉ định. Tài khoản và nhóm này phải tồn tại trong hệ thống.

**Hai điểm dễ hiểu sai:**

1. Directive `user` **không quyết định UID của master**. Master nhận danh tính từ cách dịch vụ hoặc lệnh Nginx được khởi chạy; nếu master vốn đã không có quyền root, Nginx không thể tự chuyển worker thành một UID tùy ý chỉ nhờ directive này. Trong trường hợp đó Nginx có thể cảnh báo rằng directive `user` chỉ có ý nghĩa khi master chạy với đặc quyền siêu người dùng.
2. Không có `user` riêng cho mỗi virtual host. **Các `server` và `location` trong cùng một instance dùng chung nhóm worker**. Đặt hai website vào hai khối `server` không tự tạo cách ly bằng tài khoản Unix.

Thông thường người dùng **không** nên đổi worker thành `root` để khắc phục lỗi quyền. Cách đúng là xác định tài nguyên worker cần truy cập và cấp quyền có phạm vi hẹp cho tài nguyên đó.

### 1.3. Xác minh tiến trình thay vì đoán từ cấu hình

Trên Linux, kiểm tra danh tính thực tế:

~~~bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
~~~

Một kết quả minh họa:

~~~text
PID   PPID USER  GROUP  COMMAND
1000     1 root  root   nginx: master process /usr/sbin/nginx
1002  1000 nginx nginx  nginx: worker process
1003  1000 nginx nginx  nginx: worker process
~~~

Cột `PPID` cho thấy quan hệ cha–con; cột `USER`/`GROUP` cho biết danh tính được hiển thị của tiến trình. Nếu cần kiểm tra UID/GID và các nhóm bổ sung chính xác hơn, xem trạng thái của **PID worker**:

~~~bash
cat /proc/1002/status
~~~

Các dòng `Uid:`, `Gid:` và `Groups:` có ích khi một tiến trình thuộc nhóm bổ sung. Hãy thay `1002` bằng PID worker thực tế; không giả định worker có UID/GID giống ví dụ.

Với dịch vụ dùng systemd, cũng nên kiểm tra unit:

~~~bash
systemctl cat nginx
systemctl show nginx -p User -p Group -p DynamicUser \
  -p RuntimeDirectory -p StateDirectory
~~~

Thiết lập `User=` trong systemd, nếu có, áp dụng khi **khởi chạy cả master** theo cấu hình unit. Nó có ý nghĩa khác với directive `user` bên trong Nginx. Trường `User=` trống trong unit thường cho biết systemd không áp đặt người dùng khác, nhưng danh tính cuối cùng vẫn phải xác minh từ tiến trình đang chạy.

## 2. Quyền truy cập trên Linux: ai được đọc, ghi và đi qua đường dẫn?

### 2.1. Owner, group và mode

Mỗi tệp/thư mục Unix truyền thống có **chủ sở hữu** (owner), **nhóm** (group) và các bit quyền cho ba lớp: owner, group, others.

| Quyền | Với tệp thông thường | Với thư mục |
|---|---|---|
| `r` (read) | Đọc nội dung | Liệt kê tên mục trong thư mục |
| `w` (write) | Sửa nội dung tệp | Tạo/xóa/đổi tên mục trong thư mục khi kết hợp điều kiện phù hợp |
| `x` (execute/search) | Thực thi chương trình nếu thích hợp | **Đi xuyên qua thư mục**, tra cứu mục theo tên |
| `-` | Không có quyền tương ứng | Không có quyền tương ứng |

Ví dụ:

~~~text
drwxr-x--- root nginx /srv/www/site       # 0750
-rw-r----- root nginx /srv/www/site/index.html  # 0640
~~~

- `0750` của thư mục: owner có `rwx`, group có `r-x`, others không có quyền.
- `0640` của tệp: owner có `rw-`, group có `r--`, others không có quyền.
- Worker thuộc nhóm `nginx` có thể **đi vào thư mục** và **đọc `index.html`**, nhưng không được sửa tệp.

Điểm thường gây lỗi là quyền `x` trên thư mục: muốn worker mở `/srv/www/site/index.html`, nó phải có khả năng **đi xuyên qua mọi thư mục cha**: `/`, `/srv`, `/srv/www` và `/srv/www/site`. Tệp cuối có mode `0644` vẫn không giúp gì nếu một thư mục cha bị khóa `0700` cho tài khoản khác.

Quyền đọc danh sách thư mục (`r`) khác với quyền tìm một tệp đã biết tên (`x`). Khi phục vụ tệp tĩnh bằng đường dẫn cụ thể, worker thường cần `x` trên các thư mục cha và `r` trên tệp đích; không nhất thiết cần quyền liệt kê toàn bộ thư mục.

### 2.2. Kiểm tra đường dẫn hiệu quả

Các lệnh hữu ích:

~~~bash
namei -l /srv/www/site/index.html
ls -ld /srv /srv/www /srv/www/site
ls -l /srv/www/site/index.html
stat /srv/www/site/index.html
id nginx
~~~

`namei -l` phân rã từng thành phần đường dẫn và hiển thị owner, group, mode. `id nginx` cho biết nhóm của tài khoản trên hệ thống, nhưng nhóm hiệu lực thực tế của worker đang chạy vẫn cần kiểm tra khi cấu hình dịch vụ hoặc phiên làm việc khác biệt.

Để thử gần đúng theo tài khoản worker:

~~~bash
sudo -u nginx test -x /srv/www/site
sudo -u nginx test -r /srv/www/site/index.html
sudo -u nginx head -c 64 /srv/www/site/index.html
~~~

Lệnh chạy dưới `sudo -u nginx` là một phép thử thực tế hữu ích. Tuy nhiên, nó chưa mô phỏng đầy đủ mọi yếu tố của worker: nhóm bổ sung, namespace, chroot, systemd sandbox, SELinux/AppArmor hoặc ACL có thể tạo khác biệt.

### 2.3. ACL và chính sách bắt buộc

Ngoài các bit `rwx` thông thường, quyền có thể bị ảnh hưởng bởi:

- **POSIX ACL:** cấp quyền cho một user/group cụ thể, xem bằng `getfacl /path/to/file` khi hệ thống hỗ trợ.
- **SELinux:** chính sách kiểm soát truy cập có thể chặn dù owner/group/mode phù hợp.
- **AppArmor:** profile có thể hạn chế đường dẫn hoặc khả năng truy cập mạng.
- **systemd sandbox:** các tùy chọn như `ProtectSystem=`, `ReadWritePaths=`, `RootDirectory=` hoặc namespace khác có thể khiến đường dẫn trong service khác với shell.
- **Mount options, container volumes, root filesystem read-only:** có thể ngăn ghi hoặc làm đường dẫn không hiện diện.

Vì vậy, “`chmod` rồi mà vẫn lỗi” chưa chứng minh Nginx bị lỗi: còn phải xem chính sách và ngữ cảnh thực thi của tiến trình.

## 3. Gán quyền cho từng loại tài nguyên Nginx

Không nên áp cùng một mode cho mọi thư mục. Tài nguyên được đọc khi khởi động khác với tài nguyên mà worker cần ghi trong khi xử lý request.

| Tài nguyên | Bên thường cần truy cập | Kiểu quyền nên cân nhắc |
|---|---|---|
| Cấu hình Nginx và file `include` | Master khi khởi động/reload; người quản trị khi sửa | Root/quản trị sở hữu; đọc đúng phạm vi; không cho worker quyền ghi |
| Tệp nội dung tĩnh (`root`, `alias`) | Worker khi phục vụ request | Thư mục có `x` và tệp có `r` cho UID/GID worker; thông thường không cấp `w` |
| Khóa riêng TLS | Bên nạp khóa: thường là master lúc đọc cấu hình; trường hợp chứng chỉ động có thể khác | Chỉ user thực sự cần được đọc; bảo vệ như bí mật, không cấp world-read |
| Access/error log | Master có thể mở/reopen file, worker ghi qua file descriptor đã mở | Quyền theo cơ chế khởi động/rotate; không mặc định cần world-write |
| Proxy cache, tệp tạm body/upload | Worker và các thành phần Nginx liên quan khi xử lý request | Directory ghi được bởi tiến trình cần tạo/sửa/xóa dữ liệu |
| Unix socket của backend | Worker kết nối đến socket; backend tạo và lắng nghe socket | Quyền cho phép kết nối ở socket và `x` ở các thư mục cha |
| PID/runtime files | Master hoặc tiến trình được service manager quản lý | Đường dẫn ghi được bởi danh tính master thực tế |
| Thư mục ứng dụng chứa mã nguồn, cấu hình nhạy cảm | Chỉ dịch vụ cần thiết | Không mở rộng quyền chỉ để Nginx khởi động |

Quyền được kiểm tra **tại thời điểm có thao tác**. Ví dụ master root có thể mở log trước khi chuyển quyền worker; worker sau đó ghi qua file descriptor đã được mở sẵn. Điều đó không đồng nghĩa worker có quyền tùy ý mở, tạo hoặc xóa mọi file trong `/var/log/nginx`.

Một số module hoặc cấu hình khiến thời điểm đọc tệp khác với ví dụ phổ biến. Khi không chắc chắn, hãy quan sát tiến trình nào nhận lỗi `Permission denied` trong log và phép thử thực tế.

## 4. Ví dụ phục vụ website tĩnh bằng worker ít đặc quyền

Giả sử Nginx chạy với worker `nginx:nginx` và website nằm tại `/srv/www/site`. Mục tiêu là worker **đọc được** HTML nhưng **không sửa được** nội dung do quản trị viên triển khai.

Trước tiên, bảo đảm nhóm `nginx` tồn tại và worker thật sự thuộc nhóm đó; trên Debian/Ubuntu được đóng gói theo cách phổ biến, tên tương ứng có thể là `www-data`.

Ví dụ tạo website thử nghiệm:

~~~bash
sudo install -d -m 0755 /srv/www
sudo install -d -o root -g nginx -m 0750 /srv/www/site

printf '<h1>Nginx permission demo</h1>\n' |
  sudo tee /srv/www/site/index.html >/dev/null

sudo chown root:nginx /srv/www/site/index.html
sudo chmod 0640 /srv/www/site/index.html
~~~

Kiểm tra thêm quyền `x` trên `/srv` và `/srv/www`. Đoạn lệnh không chủ ý thay đổi quyền hàng loạt của các thư mục khác trong hệ thống.

Ví dụ cấu hình server, đặt bên trong `http`:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Kiểm thử:

~~~bash
sudo nginx -t
curl -i -H 'Host: example.test' http://127.0.0.1:8080/
~~~

`nginx -t` kiểm tra cấu hình và cố mở một số tài nguyên cần thiết; câu lệnh này **không** thay thế phép thử quyền worker đối với mọi tệp có thể được truy cập lúc runtime. Sau khi sửa cấu hình, cần nạp lại bằng cơ chế vận hành thích hợp (ví dụ `sudo systemctl reload nginx` nếu unit hỗ trợ) trước khi gửi request. Khi cấu hình chỉ được minh họa mà chưa cài đặt lên máy, lệnh `curl` dĩ nhiên chưa thể cho kết quả.

### 4.1. Vì sao tệp `0644` vẫn có thể trả 403?

Ví dụ quyền:

~~~text
drwx------ deploy deploy /srv/www
-rw-r--r-- root   root   /srv/www/site/index.html
~~~

Worker `nginx` không có `x` trên `/srv/www`, vì vậy không thể tra cứu `site/index.html` bất kể tệp cuối đọc được bởi others. Error log có thể ghi:

~~~text
open() "/srv/www/site/index.html" failed (13: Permission denied)
~~~

Trong tình huống này, nên cấp **quyền đi xuyên thư mục phù hợp** cho worker hoặc nhóm của worker; đừng sửa bằng `chmod -R 777 /srv/www`. Với tài nguyên chỉ để đọc, quyền ghi diện rộng vừa dư thừa vừa tạo rủi ro chèn/sửa nội dung.

### 4.2. Quyền ghi của ứng dụng khác quyền đọc của Nginx

Nếu website do hệ thống deploy hoặc ứng dụng tạo file mới, cần phân rõ:

- **Tài khoản deploy/ứng dụng:** tạo và cập nhật nội dung, sở hữu quyền ghi khi cần.
- **Tài khoản Nginx worker:** chỉ cần đọc hoặc kết nối backend.
- **Thư mục upload:** nếu Nginx trực tiếp ghi body tạm, quyền phải cấp cho đường dẫn tạm tương ứng; nếu ứng dụng lưu upload trong backend riêng, không mặc định cho Nginx quyền ghi toàn bộ thư mục ứng dụng.

Cơ chế `umask` hoặc default ACL có thể quyết định mode của **file mới**. Một lần `chmod` các file hiện tại không bảo đảm file được tạo sau sẽ có quyền giống hệt; nên thiết kế quy trình deploy sao cho tệp mới tiếp tục đọc được bởi worker.

## 5. Khóa TLS và sự khác nhau giữa startup với runtime

Ví dụ HTTPS:

~~~nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;

    location / {
        root /srv/www/site;
    }
}
~~~

Với chứng chỉ/khóa được chỉ định bằng **đường dẫn tĩnh** trong mô hình master có đặc quyền, master thường nạp thông tin khóa trong lúc đọc cấu hình. Có thể bảo vệ tệp khóa riêng như sau nếu chính master root là tiến trình cần mở:

~~~bash
sudo chown root:root /etc/nginx/tls/site.key
sudo chmod 0600 /etc/nginx/tls/site.key
~~~

Chú ý hai ngoại lệ quan trọng:

1. Nếu **master chạy không phải root**, tài khoản chạy master phải có quyền đọc khóa ngay từ lúc khởi động hoặc reload. Tệp `0600 root:root` sẽ khiến tiến trình này không đọc được.
2. Với cấu hình **chứng chỉ/khóa có biến trong đường dẫn** (chẳng hạn chọn chứng chỉ theo tên host tại handshake), thao tác nạp có thể xảy ra **trong worker tại runtime**. Khi đó người dùng worker cũng cần quyền phù hợp với đường dẫn và tệp bí mật.

Không nên sửa lỗi TLS bằng cách làm khóa riêng thành `0644` hoặc chép khóa vào thư mục public. Việc chọn owner, nhóm hoặc ACL cần dựa trên tiến trình **thực sự đọc khóa**. Cũng cần bảo vệ bản sao lưu, quyền mount volume và cách cung cấp secret trong container; khóa nạp vào bộ nhớ vẫn là thông tin nhạy cảm.

Dấu hiệu quyền khóa bị từ chối thường xuất hiện **trong lúc `nginx -t`, start hoặc reload**, trước khi client có HTTP response. Nếu TLS bắt tay được nhưng website trả 403, hãy xem quyền file web và access rules; đó là hai vấn đề khác nhau.

## 6. Reverse proxy: TCP và Unix socket có yêu cầu quyền khác nhau

### 6.1. Backend qua TCP

~~~nginx
upstream app_tcp {
    server 127.0.0.1:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://app_tcp;
    }
}
~~~

Worker mở kết nối mạng đến backend qua TCP. Quyền `rwx` của file web không chi phối trực tiếp việc kết nối này; nếu bị chặn, hãy kiểm tra tiến trình backend, địa chỉ/cổng, firewall, network namespace và chính sách SELinux/AppArmor liên quan. Nginx có thể trả 502 khi không kết nối được, nhưng cần đọc error log để biết nguyên nhân cụ thể.

### 6.2. Backend qua Unix socket

Với socket `/run/myapp/app.sock`, việc kết nối còn phụ thuộc vào quyền của socket và các thư mục cha.

~~~nginx
upstream app_unix {
    server unix:/run/myapp/app.sock;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://app_unix;
    }
}
~~~

Một trạng thái quyền phù hợp trên Linux có thể là:

~~~text
drwxr-x--- app nginx /run/myapp
srw-rw---- app nginx /run/myapp/app.sock
~~~

Worker thuộc nhóm `nginx` có quyền đi qua thư mục cha và kết nối đến socket theo mode được cấu hình. Hãy thiết lập **owner/group/mode tại phía backend tạo socket** (hoặc systemd socket unit), để quyền vẫn đúng sau mỗi lần backend restart. Đổi mode thủ công trên socket đang chạy chỉ là cách khắc phục tạm và dễ bị mất khi socket được tạo lại.

Lỗi tiêu biểu trong error log:

~~~text
connect() to unix:/run/myapp/app.sock failed (13: Permission denied) while connecting to upstream
~~~

Đây là **lỗi quyền truy cập socket**; không nên đổi quyền thư mục web hoặc bỏ `proxy_pass`. Ngược lại, `(111: Connection refused)` thường gợi ý không có tiến trình đang chấp nhận kết nối trên socket dù đường dẫn có tồn tại. Cần phân biệt hai tình huống.

Nếu ứng dụng backend dùng WebSocket hoặc gRPC, quyền truy cập backend vẫn là một phần của vấn đề dù cách chuyển tiếp giao thức khác nhau: WebSocket cần cấu hình nâng cấp kết nối HTTP phù hợp, còn gRPC thường dùng `grpc_pass`/HTTP/2. Việc giao thức được cấu hình đúng không thay thế quyền hệ điều hành.

## 7. Log, cache và thư mục tạm: nơi worker cần ghi

### 7.1. Access log và error log

~~~nginx
http {
    log_format brief '$remote_addr "$request" $status $request_time';

    access_log /var/log/nginx/access.log brief;
    error_log  /var/log/nginx/error.log warn;

    server {
        listen 8080;
        # ...
    }
}
~~~

Các đường dẫn `access_log` và `error_log` có thể được mở bởi master có đặc quyền, rồi worker sử dụng file descriptor đã mở. Vì vậy, **worker ghi được log không chứng minh thư mục log mở quyền ghi cho worker**.

Khi log được xoay vòng, cần bảo đảm quy trình tạo file mới và yêu cầu Nginx **mở lại log** được cấu hình đúng (ví dụ tín hiệu reopen hoặc cơ chế tích hợp logrotate). Thay đổi owner/mode của file log mới mà không kiểm tra cách reopen có thể làm mất log. Hãy dùng phương thức quản lý log phù hợp với gói cài đặt, thay vì mở quyền `0777` cho thư mục log.

Trong container, nhiều cấu hình ghi `error_log stderr` và `access_log /dev/stdout` để hệ thống thu thập log của container, tránh cần thư mục log có quyền ghi ở filesystem.

### 7.2. Proxy cache và tệp tạm

Các tính năng **proxy cache**, đệm request body và đệm response từ upstream có thể sinh file trong hệ thống tệp. Ví dụ:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/proxy
        levels=1:2
        keys_zone=appcache:10m
        max_size=256m
        inactive=30m;

    client_body_temp_path /var/lib/nginx/client_body;
    proxy_temp_path /var/lib/nginx/proxy_temp;

    upstream app {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_cache appcache;
            proxy_pass http://app;
        }
    }
}
~~~

Trong cấu hình này, quá trình xử lý request cần tạo/ghi/xóa tệp dưới những thư mục tương ứng; phải bảo đảm người dùng thực hiện thao tác đó có quyền thích hợp, thư mục cha có thể truy cập và volume không bị mount chỉ đọc. Cấu hình `proxy_cache` có thể không tạo file cho mọi request, chẳng hạn khi response không đủ điều kiện cache.

Với master/worker `nginx` theo mô hình minh họa, một lựa chọn là cấp riêng thư mục cache cho tài khoản này:

~~~bash
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy
sudo install -d -o nginx -g nginx -m 0750 /var/lib/nginx/client_body
sudo install -d -o nginx -g nginx -m 0750 /var/lib/nginx/proxy_temp
~~~

Các thư mục cha phải tồn tại và cho phép đi xuyên; cấu trúc thực tế còn phụ thuộc gói cài đặt và sandbox. Với production, không ghi đè quyền sẵn có của thư mục dùng chung khi chưa xác định tiến trình nào sử dụng chúng.

**Cấp quyền ghi có chọn lọc:** website tĩnh có thể là `root:nginx` với mode `0640`; cache có thể thuộc `nginx:nginx` với thư mục `0750`. Sự khác biệt này có chủ đích: worker cần **đọc** một loại tài nguyên và **ghi** một loại khác.

## 8. Khi master không chạy root: systemd, container và cổng mạng

### 8.1. Chạy Nginx bằng tài khoản không đặc quyền

Một triển khai có thể chủ động cho **cả master lẫn worker** chạy bằng UID thường thông qua systemd hoặc container. Khi đó:

- Directive `user` không còn là công cụ chuyển danh tính từ root; thường bỏ directive này khỏi cấu hình dành riêng cho môi trường non-root.
- Master phải đọc được cấu hình và những tệp TLS cần nạp.
- Master phải ghi được PID file và các tài nguyên khởi tạo cần thiết; worker phải ghi được cache/temp, và đọc được file web.
- Nên dùng cổng không đặc quyền, ví dụ `8080` hoặc `8443`. Quyền gắn vào cổng đặc quyền phụ thuộc cấu hình kernel/capabilities của môi trường; không mặc nhiên cấp quyền chỉ vì Nginx hoạt động ở cổng 443 trước đó.
- Nếu filesystem của container là read-only, các thư mục runtime cần ghi phải được chuẩn bị bằng volume hoặc mount phù hợp.

Một cấu hình tối giản mang tính minh họa cho môi trường đã chuẩn bị các thư mục có quyền đúng:

~~~nginx
worker_processes auto;
pid /run/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    access_log /dev/stdout;
    client_body_temp_path /var/lib/nginx/client_body;
    proxy_temp_path /var/lib/nginx/proxy_temp;

    server {
        listen 8080;
        server_name localhost;
        root /srv/www/site;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Trong systemd, có thể dùng **các thiết lập tương ứng** trong unit hoặc override, chẳng hạn:

~~~ini
[Service]
User=nginx
Group=nginx
RuntimeDirectory=nginx
StateDirectory=nginx
~~~

Systemd có thể tạo `/run/nginx` và `/var/lib/nginx` theo danh tính service. Cấu hình thực tế phải được phối hợp với unit do bản phân phối cung cấp, TLS, logging, các tùy chọn sandbox và các đường dẫn do Nginx dùng. Không nên sao chép override minh họa vào dịch vụ production trước khi kiểm tra toàn bộ đường dẫn cần thiết và cơ chế reload.

### 8.2. Cổng 80/443 không đồng nghĩa toàn bộ worker phải chạy root

Trong mô hình có master đặc quyền, master có thể mở socket lắng nghe trên 80/443 rồi để worker không đặc quyền tiếp nhận và phục vụ kết nối. Trong môi trường không root, việc lắng nghe cổng thấp còn phụ thuộc hệ điều hành, namespace và các capability như `CAP_NET_BIND_SERVICE`. Các cơ chế đó cần cấp tối thiểu và được kiểm tra ở chính môi trường triển khai.

Do đó, khi cần dùng HTTPS 443, lựa chọn phù hợp có thể là giữ master có quyền khởi tạo cần thiết nhưng worker giảm quyền, hoặc chạy toàn bộ Nginx non-root sau một load balancer/proxy chuyển tiếp từ 443 sang 8443. Việc chọn cách nào phụ thuộc mô hình bảo mật và triển khai.

## 9. Quy trình chẩn đoán lỗi quyền truy cập

Khi gặp 403, 502 hoặc lỗi startup, hãy xác định **thao tác thất bại và tiến trình thực hiện** trước khi sửa owner/mode.

### Bước 1: Xác định danh tính và giới hạn của tiến trình

~~~bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
systemctl show nginx -p User -p Group -p ProtectSystem \
  -p ReadWritePaths -p RuntimeDirectory -p StateDirectory
~~~

Lệnh `systemctl` dùng được khi Nginx được quản lý bởi systemd; container có thể không sử dụng systemd. Nếu worker xuất hiện với user khác dự kiến, kiểm tra cả Nginx `user` và cách dịch vụ được khởi chạy.

### Bước 2: Đọc thông báo lỗi thật

~~~bash
sudo nginx -t
sudo journalctl -u nginx -n 80 --no-pager
sudo tail -n 80 /var/log/nginx/error.log
~~~

Đường dẫn log thay đổi theo cấu hình, và `nginx -t` chạy bằng `sudo` có thể có đặc quyền khác với master non-root mà systemd thực sự khởi chạy. Phải đối chiếu log của chính lần chạy lỗi.

Ví dụ các nhóm lỗi:

| Dấu hiệu | Nghi vấn ưu tiên | Kiểm tra |
|---|---|---|
| `open() ".../index.html" failed (13: Permission denied)` | Worker không đọc được tệp hoặc không đi xuyên thư mục cha | `namei -l`, owner/group/mode, ACL, policy |
| 403 khi truy cập một thư mục | Thiếu index, bị access rule chặn hoặc quyền tệp/thư mục | Error log, `index`, `autoindex`, `allow`/`deny`, `root`/`alias` |
| `connect() to unix:... failed (13: Permission denied)` | Worker không kết nối được socket backend | Mode/group socket, `x` thư mục cha, SELinux/AppArmor |
| `connect() ... failed (111: Connection refused)` | Backend không nghe trên socket/port | Trạng thái backend, socket/port, log backend |
| `cannot load certificate key ... Permission denied` | Bên nạp khóa không đọc được tệp TLS | UID của master/worker theo cách nạp, quyền khóa và cha |
| `mkdir() ... failed (13: Permission denied)` | Thư mục chứa temp/cache/runtime thiếu quyền tạo | Owner/group, mode trên parent, mount, sandbox |
| `open() "...nginx.pid" failed (13: Permission denied)` | Master không thể ghi PID file | UID master, `pid`, RuntimeDirectory và sandbox |
| Log ngừng ghi sau logrotate | File mới/reopen không có quyền hoặc cơ chế reopen sai | Owner file mới, logrotate, tín hiệu reopen, error log |

**Mã HTTP không đủ để phân loại lỗi.** 403 cũng có thể do luật truy cập trong Nginx hoặc backend trả về; 502 có thể do backend trả response sai, đứt kết nối hoặc lỗi khác. Luôn đọc error log và so sánh `$upstream_status`/`$upstream_addr` nếu đã cấu hình.

### Bước 3: Kiểm tra đường dẫn và đối chiếu với worker

~~~bash
namei -l /srv/www/site/index.html
ls -ld /run/myapp
ls -l /run/myapp/app.sock
sudo -u nginx test -r /srv/www/site/index.html
~~~

Nếu mọi quyền truyền thống đều hợp lý nhưng lỗi `EACCES` vẫn xuất hiện, kiểm tra ACL và cơ chế bắt buộc. Trên hệ có SELinux, kiểm tra trạng thái và các bản ghi từ chối tương ứng; trên hệ có AppArmor, xem profile hiện hành và log của kernel/system. Cần **sửa chính sách hoặc gán nhãn phù hợp** theo hướng dẫn của hệ thống, không tắt toàn bộ bảo vệ để che lỗi.

### Bước 4: Sửa đúng tài nguyên rồi tái hiện request

Ví dụ, nếu worker thiếu `x` trên thư mục web, chỉ cấp quyền đi xuyên phù hợp. Nếu socket do backend tạo với group sai, sửa cấu hình backend hoặc socket unit. Nếu Nginx non-root thiếu quyền ghi temp, chỉ cấp một thư mục runtime riêng. Sau thay đổi, kiểm tra lại bằng **cùng URI/Host và cùng đường chạy** đã từng báo lỗi; với các thay đổi cấu hình thì kiểm tra cú pháp và reload bằng cơ chế tương ứng.

Tránh ba cách sửa sai thường gặp: chạy toàn bộ worker bằng root, `chmod -R 777` trên thư mục dự án, hoặc cấp quyền đọc đại trà cho khóa riêng TLS. Các cách đó có thể làm biến mất triệu chứng nhưng mở rộng quyền quá mức.

## 10. Những tình huống thực tế cần phân biệt

**Tình huống A — tệp tĩnh trả 403 sau deploy.** Trang `/` chạy được tuần trước nhưng sau đợt deploy mới trả 403. Worker vẫn là `nginx`; file mới thuộc `deploy:deploy` với mode `0600`. Cần thiết lập lại quy tắc tạo file của quy trình deploy hoặc cấp quyền đọc có giới hạn cho worker qua nhóm/ACL. Nếu chỉ `chmod` file hiện tại mà không sửa quy trình tạo file, lỗi có thể lặp lại ở lần deploy sau.

**Tình huống B — HTTP backend chạy nhưng Nginx trả 502 qua socket.** Ứng dụng chạy bình thường, nhưng worker không kết nối được `/run/myapp/app.sock`. Error log báo `(13: Permission denied)`; socket được tạo lại mỗi lần restart với `app:app` và `0600`. Sửa owner/group/mode từ phía backend hoặc unit tạo socket, bảo đảm quyền thư mục cha phù hợp. Không cần sửa file web.

**Tình huống C — chuyển Nginx vào container non-root.** Trước đây master root nạp khóa TLS `0600 root:root` và ghi PID ở `/run/nginx.pid`. Sau khi chạy container bằng UID thường, start thất bại vì không mở được khóa và không ghi được PID. Cần cấp quyền đọc khóa cho đúng danh tính được phép và đặt PID/runtime directory tại vùng ghi được, đồng thời xem lại cấu hình cổng và temp. Việc container đã dùng `user nginx;` trong cấu hình không tự cấp quyền truy cập cần thiết cho master.

**Tình huống D — access log ghi được nhưng cache trả lỗi.** Log file có thể đã được master mở khi khởi động; việc ghi log qua descriptor không chứng minh worker có quyền tạo file dưới `/var/cache/nginx`. Hãy kiểm tra riêng thư mục cache, filesystem và sandbox.

## 11. Bài tập tự kiểm tra

1. Master chạy `root` và worker chạy `nginx`. Ai thường đọc file `/srv/www/site/index.html` khi một request HTTP đến? Vì sao master root không tự giải quyết được lỗi 403 của worker?
2. Tệp `index.html` có mode `0644` nhưng một thư mục cha là `0700 deploy:deploy`. Điều gì xảy ra và cần kiểm tra bằng lệnh nào?
3. Nếu hai `server` khác nhau cùng chạy trong một Nginx instance, liệu có thể đặt `user` riêng cho mỗi server để cách ly website? Giải thích giới hạn của mô hình worker.
4. Vì sao `sudo nginx -t` thành công nhưng service chạy bằng `User=nginx` lại không khởi động được khi đọc khóa TLS?
5. So sánh lỗi `(13: Permission denied)` và `(111: Connection refused)` trên Unix socket backend. Trường hợp nào ưu tiên kiểm tra mode/owner, trường hợp nào ưu tiên kiểm tra tiến trình lắng nghe?
6. Một cấu hình bật `proxy_cache`, nhưng worker không có quyền ghi `/var/cache/nginx/proxy`. Bạn sẽ sửa quyền cho đối tượng nào và vì sao không cần cho worker quyền ghi thư mục web?
7. Sau logrotate, file access log mới thuộc `root:root`. Có thể kết luận ngay worker sẽ không ghi được log không? Hãy liên hệ cơ chế master mở/reopen file descriptor.
8. Thiết kế bộ quyền tối thiểu cho ba đường dẫn: `/srv/www/site` (nội dung chỉ đọc), `/var/cache/nginx/proxy` (cache có thể ghi) và `/etc/nginx/tls/site.key` (khóa TLS). Nêu rõ tiến trình nào cần thao tác gì và một phương pháp xác minh thực tế.

Khi thực hành, hãy ghi lại **UID/GID master và worker**, **mode của từng thành phần đường dẫn**, **thao tác bị từ chối**, **dòng error log** và **quyền đã điều chỉnh**. Những dữ kiện này cho phép lý giải nguyên nhân chính xác hơn việc thử nhiều lần với `chmod`.
