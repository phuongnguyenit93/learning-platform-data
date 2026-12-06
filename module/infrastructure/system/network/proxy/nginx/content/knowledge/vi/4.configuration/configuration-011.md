# Kiểm tra cú pháp bằng nginx -t và xem cấu hình hợp nhất bằng nginx -T

## 1. Mục tiêu và tình huống sử dụng

Nginx có thể là web server, reverse proxy, điểm kết thúc TLS/HTTPS và bộ cân bằng tải ở phía trước ứng dụng. Hệ thống thực tế thường có nhiều tệp cấu hình: tệp chính khai báo tiến trình, HTTP và các module; tệp con định nghĩa virtual host bằng `server`, tuyến URL bằng `location`, nhóm backend bằng `upstream`, cache, WebSocket, gRPC, giới hạn lưu lượng, kiểm soát truy cập và logging.

Khi sửa một phần nhỏ, ví dụ chuyển `proxy_pass` từ backend A sang backend B, thay đổi có thể thất bại vì nhiều nguyên nhân: thiếu dấu `;`, dấu ngoặc nhọn không khớp, khai báo sai ngữ cảnh, chỉ thị của module chưa được cài, file `include` không được nạp hoặc người vận hành kiểm tra nhầm cấu hình của một bản Nginx khác.

Hai lệnh quan trọng trong quy trình này là:

- **`nginx -t`**: kiểm tra cú pháp cấu hình và thử mở những tệp được Nginx tham chiếu trong quá trình kiểm tra.
- **`nginx -T`**: thực hiện kiểm tra như `-t` và đồng thời in nội dung tệp cấu hình chính cùng các tệp được nạp qua `include`.

Bài học thuộc chương **Cấu hình**, mô-đun **NETWORK_PROXY_NGINX**. Sau khi học, người đọc có thể giải thích sự khác biệt giữa hai tùy chọn, tìm lỗi qua số dòng và đường dẫn tệp, truy vết các `include`, xác định vì sao một virtual host không xuất hiện và thiết kế quy trình kiểm chứng an toàn trước khi reload Nginx.

## 2. Cấu hình Nginx là cây ngữ cảnh và tệp include

### 2.1. Ví dụ hệ thống có hai tệp

Giả sử môi trường thực hành sử dụng `/etc/nginx/nginx.conf` làm tệp chính:

~~~nginx
# /etc/nginx/nginx.conf
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    include /etc/nginx/conf.d/*.conf;
}
~~~

Tệp thứ hai là `/etc/nginx/conf.d/app.conf`:

~~~nginx
# /etc/nginx/conf.d/app.conf
server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;

    location /api/ {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        root /srv/www;
        try_files $uri =404;
    }
}
~~~

Cây cấu hình được đọc có thể hình dung như sau:

~~~text
nginx.conf
├── worker_processes
├── events { ... }
└── http {
      ├── upstream app_backend { ... }
      └── include /etc/nginx/conf.d/*.conf
                 └── app.conf
                     └── server {
                           ├── listen / server_name
                           ├── location /api/      -> app_backend
                           └── location /static/   -> /srv/www/...
                        }
   }
~~~

Dù `server` được đặt ở một tệp riêng, nó **vẫn nằm trong ngữ cảnh `http`** bởi vị trí `include`. Nếu nạp cùng tệp trong khối `events`, Nginx sẽ báo sai ngữ cảnh. `include` tổ chức nội dung thành các tệp; nó không tự tạo hay đổi ngữ cảnh.

Các đường dẫn và cổng trong ví dụ chỉ phục vụ thực hành, cần đổi theo môi trường triển khai. `/static/logo.png` tương ứng với `/srv/www/static/logo.png` khi dùng `root /srv/www;` trong mẫu này.

### 2.2. “Cấu hình hợp nhất” không phải bộ cấu hình đã chuẩn hóa

Khi chạy `nginx -T`, Nginx thường in phần nội dung của từng tệp kèm marker cho biết nguồn gốc, chẳng hạn:

~~~text
# configuration file /etc/nginx/nginx.conf:
worker_processes auto;
...
    include /etc/nginx/conf.d/*.conf;
...
# configuration file /etc/nginx/conf.d/app.conf:
server {
    listen 8080;
    ...
}
~~~

Các dấu `...` trong ví dụ chỉ là phần được rút gọn để dễ đọc. Đầu ra thực sẽ chứa nội dung các tệp được nạp, không chỉ những dòng trên.

Từ “hợp nhất” nên hiểu là **có thể xem tệp chính và các tệp include trong cùng một đầu ra**. `nginx -T` không xuất ra một file mới mà mọi chỉ thị `include` đã được thay thế, mọi giá trị kế thừa được tính sẵn và mọi `location` được sắp xếp lại. Để biết request thực sự được xử lý bởi `server` và `location` nào, vẫn phải áp dụng quy tắc chọn virtual host, độ ưu tiên location và cơ chế rewrite/proxy của Nginx.

## 3. Kiểm tra bằng `nginx -t`

### 3.1. Chạy lệnh

Trên Linux:

~~~bash
sudo nginx -t
~~~

Một kết quả thành công thông thường:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

Trong đó:

- `syntax is ok`: parser hiểu được cấu trúc cấu hình và các chỉ thị có mặt theo binary/module đang dùng.
- `test is successful`: Nginx đã hoàn tất các bước kiểm tra của chế độ `-t`, bao gồm việc thử mở các tệp tham chiếu cần thiết theo cơ chế kiểm tra.

Thông báo có thể hơi khác giữa bản đóng gói. Mã thoát của tiến trình được dùng trong script: **0 biểu thị thành công, khác 0 biểu thị thất bại**. Trên shell:

~~~bash
sudo nginx -t
echo $?
~~~

Phải chạy `echo $?` ngay sau lệnh vì shell cập nhật biến này sau mỗi lệnh khác. Với pipeline dùng `|`, exit status mặc định có thể thuộc chương trình cuối pipeline; khi cần kiểm tra chính xác mã lỗi của Nginx, chạy lệnh trực tiếp hoặc dùng `pipefail` trong shell hỗ trợ.

### 3.2. Những loại lỗi lệnh có thể phát hiện

| Loại vấn đề | Ví dụ | Lý do thất bại |
|---|---|---|
| Sai cú pháp | Thiếu `;`, thiếu `}` | Parser không phân tích được cấu trúc |
| Sai ngữ cảnh | `location` nằm ngoài `server` thích hợp | Directive không được phép tại vị trí đó |
| Chỉ thị không tồn tại | `brotli on;` khi thiếu module Brotli | Binary không nhận diện directive |
| Tham số không hợp lệ | Dùng giá trị sai kiểu cho một directive | Kiểm tra tham số hoặc parser phát hiện lỗi |
| Khai báo xung đột | Trùng một số định nghĩa upstream/vùng nhớ/listener | Vi phạm quy tắc cấu hình |
| Tệp tham chiếu có vấn đề | Tệp include, certificate hoặc key không thể mở/đọc | Không hoàn tất bước kiểm tra cần thiết |
| Một số lỗi khởi tạo khác | Tùy mô-đun, tài nguyên và phiên bản | Bản dựng phát hiện lỗi trong quá trình test |

Lưu ý: `-t` thử mở một số tệp tham chiếu, **không có nghĩa kiểm tra sự tồn tại và quyền đọc của tất cả tệp mà request trong tương lai có thể truy cập**. Ví dụ `root /srv/www;` có thể hợp lệ dù một file ảnh cụ thể chưa tồn tại.

### 3.3. Những gì `-t` không bảo đảm

Một cấu hình vượt qua `nginx -t` vẫn có thể gặp lỗi khi xử lý lưu lượng:

- Backend sau `proxy_pass` không chạy, firewall từ chối kết nối hoặc upstream trả lỗi 502/504.
- `server_name` và `listen` hợp lệ nhưng request đi vào virtual host mặc định khác mong đợi.
- Hai cấu hình `proxy_pass` hợp lệ nhưng truyền URI khác nhau, làm ứng dụng trả 404.
- Chứng chỉ TLS có thể đọc được nhưng hostname/SNI, chuỗi tin cậy hoặc thời hạn lại không phù hợp với client.
- Điều kiện cache HIT/MISS, WebSocket upgrade, gRPC hoặc `limit_req` hoạt động khác yêu cầu.
- Tệp tĩnh thực tế thiếu, filesystem không cho phép worker đọc hoặc storage bị chậm.
- Service chưa reload, vì `-t` **chỉ kiểm tra cấu hình trên đĩa**, không tự áp dụng nó vào worker đang chạy.

Vì thế `nginx -t` là bước kiểm tra nền tảng trước triển khai, cần kết hợp kiểm thử request và quan sát log/metric sau reload.

## 4. Xem cấu hình đã đọc bằng `nginx -T`

### 4.1. Dùng chữ T viết hoa

~~~bash
sudo nginx -T
~~~

`-T` trước hết kiểm tra cấu hình tương tự `-t`, sau đó xuất các tệp được đọc. Kết quả kiểm tra/lỗi thường được ghi ra stderr, còn dump nội dung cấu hình ra stdout. Trên terminal hai luồng thường xuất hiện cùng nhau.

Để cuộn xem:

~~~bash
sudo nginx -T 2>&1 | less
~~~

Để tìm nhanh những phần liên quan đến virtual host hoặc proxy:

~~~bash
sudo nginx -T 2>&1 | grep -nE 'configuration file|include |server_name|upstream |proxy_pass'
~~~

`grep` chỉ cho biết những dòng khớp biểu thức, vì vậy cần xem các dòng trước/sau để hiểu một `proxy_pass` thuộc `location` và `server` nào. Khi `nginx -T` thất bại nhưng được pipe qua `grep`, mã thoát của pipeline có thể gây hiểu lầm; trong tự động hóa, kiểm tra riêng `nginx -t` hoặc bật xử lý exit code phù hợp.

### 4.2. Tìm nguyên nhân tệp không được nạp

Giả sử nhóm vừa tạo `/etc/nginx/conf.d/new-app.conf.disabled` và muốn thêm virtual host, nhưng test thành công mà request không thay đổi. Nếu tệp chính chỉ có:

~~~nginx
include /etc/nginx/conf.d/*.conf;
~~~

thì `new-app.conf.disabled` **không khớp** `*.conf`. Tệp có thể không được nạp dù lệnh `nginx -t` thành công.

Cách điều tra:

1. Chạy `nginx -T` trên đúng máy/container.
2. Tìm marker `# configuration file ...new-app...`.
3. Nếu không xuất hiện, xem chuỗi `include` và tên file có khớp glob hay không.
4. Nếu có xuất hiện, kiểm tra khối `server`, `listen`, `server_name`, TLS và `location`.
5. Xác nhận file đã được reload vào service trước khi thử hành vi runtime.

Một mẫu `include` trỏ đến glob không khớp file nào có thể không tạo lỗi; đừng suy ra rằng site mới đã được nạp chỉ vì `syntax is ok`.

### 4.3. Các cạm bẫy khi đọc dump

- **Nhầm tệp:** trên máy có nhiều binary Nginx hoặc nhiều container, `nginx -T` có thể đang đọc một bản cấu hình khác.
- **Nhầm thời điểm:** dump phản ánh tệp trên đĩa ở thời điểm chạy lệnh; worker hiện tại có thể vẫn phục vụ bằng cấu hình trước lần reload gần nhất.
- **Nhầm kế thừa:** một chỉ thị ở `http` có thể áp dụng cho `server`/`location`, trừ khi có ghi đè hoặc ngoại lệ theo module; bản dump không tính sẵn mọi giá trị hiệu lực.
- **Nhầm ưu tiên:** nhiều `location` có thể cùng khớp một request; thứ tự viết trong file không phải lúc nào cũng quyết định route cuối cùng.
- **Nhầm bí mật:** dump có thể chứa token, header xác thực, đường dẫn nội bộ hoặc dữ liệu nhạy cảm được ghi trực tiếp trong file cấu hình.

Bản in `nginx -T` **không phải ảnh chụp trạng thái đang chạy của master/worker** và cũng không phải một trình mô phỏng toàn bộ đường đi của request.

### 4.4. Giữ an toàn cho đầu ra `-T`

Vì có thể chứa thông tin nhạy cảm, hạn chế đăng dump vào ticket công khai, commit Git hoặc log CI/CD có người xem rộng. Nếu cần lưu bản để review, dùng quyền truy cập phù hợp và loại bỏ secret trước khi chia sẻ.

Ví dụ lưu file với quyền mặc định hạn chế trong Bash trên Linux:

~~~bash
umask 077
sudo nginx -T > nginx-config-review.txt 2> nginx-test.log
~~~

Điểm tinh tế: `sudo` ở đây áp dụng cho tiến trình `nginx`, còn thao tác tạo file qua `>` do shell gọi lệnh thực hiện. `umask 077` giúp file do shell tạo chỉ có quyền cho người sở hữu (tùy filesystem và chính sách). Hãy dùng thư mục được phép lưu thông tin cấu hình, bảo đảm quyền đọc/ghi phù hợp và xóa bản dump khi không còn cần thiết.

## 5. Kiểm tra đúng bản Nginx, file chính và prefix

### 5.1. Xác định binary và đường dẫn mặc định

~~~bash
nginx -v
nginx -V 2>&1
~~~

`nginx -v` cho phiên bản. `nginx -V` cung cấp thêm thông tin build, ví dụ `--prefix`, `--conf-path`, `--modules-path` và các module liên quan. Tùy nơi đóng gói, file chính có thể ở đường dẫn khác `/etc/nginx/nginx.conf`.

Đừng chỉ dựa vào lệnh `which nginx` để suy ra service đang chạy binary nào: hệ thống có thể đồng thời có bản Nginx của OS, bản tự build hoặc binary trong container. Đối chiếu command line của tiến trình, service unit và cấu hình ứng dụng thực sự sử dụng.

### 5.2. Tùy chọn `-c` và `-p`

~~~bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf

# Ví dụ phòng lab có prefix và file chính riêng.
nginx -t -p /opt/nginx-lab/ -c conf/nginx.conf
~~~

- `-c <file>`: chọn file cấu hình chính.
- `-p <prefix>`: chọn tiền tố đường dẫn Nginx, ảnh hưởng tới cách giải quyết các đường dẫn tương đối theo quy tắc tương ứng.
- Một số đường dẫn tương đối trong directive có cách giải quyết riêng, phụ thuộc module và ngữ cảnh; nên ghi rõ đường dẫn tuyệt đối khi cần tránh nhập nhằng.

**Điểm phải thống nhất:** dùng cùng binary, prefix và file cấu hình khi kiểm tra, khi reload và khi vận hành. Test một file rồi reload một service trỏ đến file khác không mang lại bảo đảm.

### 5.3. Kiểm tra cấu hình trong container

Với Docker container có tên `nginx-proxy`:

~~~bash
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -T
~~~

Hai lệnh kiểm tra file và binary **bên trong container**, nơi volume mount, quyền, module và đường dẫn có thể khác máy host. Với nhiều replica, đảm bảo artifact cấu hình được kiểm tra và triển khai nhất quán. Một kết quả trong một container không đại diện cho mọi replica nếu image, volume hoặc môi trường khác nhau.

## 6. Quy trình chỉnh sửa, kiểm tra và reload

Khi thực hành thay đổi reverse proxy hoặc virtual host, áp dụng trình tự sau:

1. **Xác định phạm vi:** site, `server`, `location`, `upstream` nào cần thay đổi; tệp nào đang chứa cấu hình.
2. **Chỉnh sửa có kiểm soát:** giữ khả năng khôi phục; tránh đồng thời sửa nhiều phần không liên quan.
3. **Chạy `nginx -t`:** yêu cầu mã thoát thành công; nếu lỗi, sửa đúng nguyên nhân.
4. **Chạy `nginx -T` khi cần:** xác nhận file include và nội dung mới thật sự nằm trong cấu hình sẽ được đọc.
5. **Reload service:** dùng công cụ quản lý tiến trình phù hợp, chẳng hạn `sudo systemctl reload nginx` trên systemd hoặc `sudo nginx -s reload` nếu được quản lý trực tiếp bằng tín hiệu Nginx.
6. **Xác nhận runtime:** kiểm tra tình trạng service, `error_log`, response HTTP/HTTPS, backend, access log và metric độ trễ.
7. **Khôi phục theo quy trình triển khai** nếu hành vi thực tế sai và kiểm tra lại sau khi khôi phục.

Ví dụ lệnh trên một hệ thống Linux dùng systemd:

~~~bash
sudo nginx -t
sudo nginx -T 2>&1 | less

# Chỉ thực hiện reload khi cấu hình và thay đổi đã được rà soát.
sudo systemctl reload nginx

systemctl status nginx
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/api/health
~~~

`nginx -t` **không tự reload**. `systemctl reload nginx` cũng không thay thế bước thử request thực tế, vì cách xử lý reload phụ thuộc service unit, và service có thể chạy nhưng route trả lỗi. Nginx thường cố gắng thay đổi cấu hình với ít gián đoạn bằng cách tạo worker mới và cho worker cũ kết thúc công việc, nhưng không thể từ đó suy ra một bảo đảm “không bao giờ gián đoạn”.

## 7. Phân tích lỗi điển hình từ `nginx -t`

### 7.1. Thiếu dấu chấm phẩy

Cấu hình sai:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test
        location / {
            return 200 "ok";
        }
    }
}
~~~

Dòng `server_name` thiếu dấu `;`. Parser có thể báo dạng:

~~~text
nginx: [emerg] directive "server_name" is not terminated by ";" ...
~~~

Đây chỉ là hình thức lỗi minh họa; vị trí dòng báo lỗi có thể nằm sau nơi gõ thiếu ký tự. Sửa thành `server_name app.example.test;` rồi chạy lại `nginx -t`.

### 7.2. Đặt HTTP server trong `events`

Cấu hình sai:

~~~nginx
events {
    worker_connections 1024;
    server {
        listen 8080;
    }
}
~~~

Có thể nhận được lỗi:

~~~text
"server" directive is not allowed here
~~~

Trong bài học này, khối HTTP `server` cần nằm trong `http`, ví dụ:

~~~nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
    }
}
~~~

Không dùng tên directive đơn lẻ để đoán context: Nginx có nhiều module và một số tên chỉ thị có thể xuất hiện trong các bối cảnh khác nhau.

### 7.3. Thiếu module hoặc tính năng không tồn tại

Cấu hình chứa `brotli on;` nhưng binary không có module tương ứng có thể gây:

~~~text
unknown directive "brotli"
~~~

Đối chiếu tài liệu đúng phiên bản, kiểm tra `nginx -V`, trạng thái module động và bản phân phối OSS/Plus. Không tải module không rõ nguồn gốc hoặc cho rằng chỉ cần thêm `include` là có thể dùng tính năng mà sản phẩm chưa cung cấp.

### 7.4. Không thể mở file hoặc lỗi TLS

Các thông báo minh họa:

~~~text
open() "/etc/nginx/conf.d/site.conf" failed (2: No such file or directory)
cannot load certificate "/etc/nginx/tls/example.crt" ...
~~~

Kiểm tra đường dẫn, quyền truy cập, symlink, file mount, định dạng chứng chỉ và cặp khóa/chứng chỉ. Không sửa bằng cách mở quyền đọc private key quá rộng. Một số tệp được kiểm tra khi parse, nhưng vẫn phải thử kết nối TLS với hostname và SNI thật sau reload.

### 7.5. Test thành công nhưng lỗi 502

Cấu hình sau hợp lệ về mặt cú pháp:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu port `9000` không có backend nghe, `nginx -t` vẫn có thể thành công. Khi client request tới `/api/`, Nginx có thể ghi lỗi kết nối và trả `502 Bad Gateway`.

Lỗi này phải điều tra bằng `error_log`, kết nối tới upstream, firewall, DNS (nếu có), timeout và trạng thái backend. Với hostname upstream, thời điểm phân giải DNS có thể thay đổi tùy kiểu cấu hình, `resolver`, biến và phiên bản; không nên kết luận mọi lỗi DNS sẽ được phát hiện ở `-t`.

### 7.6. Bảng tra nhanh

| Dấu hiệu | Nghi ngờ | Cách xử lý |
|---|---|---|
| `unexpected "}"` hoặc `unexpected end of file` | Ngoặc nhọn thiếu/thừa | Xem khối gần vị trí báo lỗi |
| `directive ... not terminated by ";"` | Thiếu `;` | Xem directive ngay trước điểm parser dừng |
| `directive ... not allowed here` | Sai context | Kiểm tra `http` → `server` → `location` |
| `unknown directive` | Sai chính tả, thiếu module, khác sản phẩm | Kiểm tra bản dựng và tài liệu |
| `open() ... failed` | Sai path/quyền/mount | Xác minh file, include, permission |
| `duplicate ...` | Trùng tên hoặc include cùng nội dung nhiều lần | Tìm các file và marker trong `nginx -T` |
| `-t` thành công, host vào site khác | `listen`, `server_name` hoặc chưa reload | Test với Host/SNI đúng và kiểm tra site mặc định |
| `-t` thành công, backend lỗi 502/504 | Kết nối upstream hoặc timeout | Đọc log, kiểm tra backend trực tiếp |

## 8. Phân tích hai lỗi logic mà `-t` không phát hiện

### 8.1. Virtual host hợp lệ nhưng request tới server khác

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 404;
}

server {
    listen 8080;
    server_name api.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Cả hai `server` đều có thể hợp lệ. Request có `Host: other.example.test` sẽ được xử lý bởi server mặc định và trả 404; test cú pháp không báo lỗi. Sử dụng `nginx -T` để xem các khối `listen`/`server_name` cùng cổng, rồi thử:

~~~bash
curl -i -H 'Host: api.example.test' http://127.0.0.1:8080/
curl -i -H 'Host: other.example.test' http://127.0.0.1:8080/
~~~

Với HTTPS, lựa chọn virtual host còn liên quan SNI. Nếu server đã lắng nghe 443 và có chứng chỉ tin cậy, có thể thử:

~~~bash
curl -v --resolve api.example.test:443:127.0.0.1 https://api.example.test/
~~~

`--resolve` định tuyến tên tới địa chỉ thử nghiệm **mà không tắt kiểm tra chứng chỉ**.

### 8.2. Dấu `/` sau `proxy_pass` đổi đường đi

Hai cấu hình cùng hợp lệ:

~~~nginx
# A: proxy_pass không có phần URI.
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

~~~nginx
# B: proxy_pass có phần URI "/".
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Với request `GET /api/users` trong trường hợp đơn giản, A có thể chuyển `/api/users`, còn B thay prefix `/api/` bằng `/` để chuyển `/users`. Trường hợp `rewrite`, regex `location`, biến trong `proxy_pass` và normalized URI có quy tắc riêng. `nginx -T` giúp thấy cấu hình được đọc; chỉ kiểm thử với backend mới khẳng định URI thật sự nhận được.

## 9. Rà soát tính năng khác bằng `nginx -T`

| Tính năng | Các chỉ thị thường cần tìm | Phép kiểm thử bổ sung |
|---|---|---|
| Reverse proxy / cân bằng tải | `upstream`, `server`, `proxy_pass`, timeout | Gọi endpoint, kiểm tra node nhận request, khi backend lỗi |
| TLS/HTTPS | `listen ... ssl`, `ssl_certificate`, `ssl_certificate_key` | Xác minh cert chain, hostname/SNI, TLS handshake |
| WebSocket | `proxy_http_version`, header `Upgrade`/`Connection`, timeout | Handshake upgrade và trao đổi dữ liệu hai chiều |
| gRPC | `grpc_pass`, cấu hình listener/HTTP2 tương thích | Client gRPC gọi RPC thật và xem trạng thái/trailers |
| Cache | `proxy_cache_path`, `proxy_cache`, `proxy_cache_key` | Xác minh HIT/MISS/BYPASS và chính sách riêng tư |
| Giới hạn lưu lượng | `limit_req_zone`, `limit_req`, `limit_conn` | Tạo tải đúng khóa và quan sát burst/status |
| Kiểm soát truy cập | `allow`/`deny`, `auth_basic`, `auth_request` nếu có | Request từ các vai trò/IP khác nhau |
| Logging | `log_format`, `access_log`, `error_log` | Kiểm tra log thực sự được ghi, đúng format và quyền |

Có chỉ thị trong dump không chứng minh tính năng hoạt động đúng. Ngược lại, không thấy một chỉ thị cụ thể cũng có thể do dùng mặc định, sử dụng cơ chế khác hoặc xử lý ở tầng bên ngoài Nginx.

## 10. Tự động hóa kiểm tra trong CI/CD

Một pipeline đáng tin cậy nên sử dụng cùng loại binary, module và cây tệp mà môi trường triển khai sẽ dùng:

~~~text
Thay đổi file .conf
        |
        v
Chuẩn bị đúng image/binary + các tệp include
        |
        v
     nginx -t --------> lỗi: dừng pipeline, đọc stderr
        |
     thành công
        v
Rà soát nginx -T khi cần đối chiếu file/site/route
        |
        v
Kiểm thử HTTP/TLS/upstream ở staging
        |
        v
Triển khai/reload và quan sát runtime
~~~

Script Bash tối giản:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

nginx -t -c /etc/nginx/nginx.conf

# Các bước thử request và triển khai chạy theo quy trình riêng.
# Chỉ dump nginx -T khi có thể kiểm soát log và dữ liệu nhạy cảm.
~~~

`set -euo pipefail` là cú pháp của **Bash**, không phải của Nginx; shell khác có thể không hỗ trợ giống hệt. Việc test trên máy build và chạy production với hai phiên bản Nginx khác nhau có thể tạo kết quả khác do module, đường dẫn, quyền hoặc option build. Cần liên kết kết quả test với đúng artifact/image được triển khai.

## 11. Bài tập vận dụng

### Bài tập 1 — Tìm lỗi

~~~nginx
events {
    worker_connections 1024;
}
http {
    server {
        listen 8080
        server_name demo.example.test;
        location / {
            return 200 "hello";
        }
    }
}
~~~

**Câu hỏi:** `nginx -t` có thể báo lỗi nào? **Gợi ý:** thiếu `;` sau `listen 8080`. Sửa dòng đó rồi test lại trước reload.

### Bài tập 2 — Vì sao host mới không xuất hiện?

Tệp chính có `include /etc/nginx/conf.d/*.conf;`, nhưng nhóm lưu cấu hình ở `/etc/nginx/conf.d/payment.conf.off`. `nginx -t` thành công, request vẫn dùng site cũ.

**Gợi ý:** glob không khớp tên mới; `nginx -T` không in marker của file ấy. Đặt tên hoặc sửa include phù hợp, kiểm tra lại rồi reload. Sau đó kiểm chứng Host/port bằng request thật.

### Bài tập 3 — Backend chết nhưng test vẫn xanh

`proxy_pass http://127.0.0.1:9999;` được khai báo hợp lệ, nhưng không có process nghe ở `9999`.

**Câu hỏi:** kết quả của `nginx -t` có thể khác response HTTP ra sao? **Gợi ý:** test vẫn có thể thành công; client request có thể nhận 502. Phải kiểm tra backend và log Nginx.

### Bài tập 4 — Phân biệt dump và runtime

Một đồng nghiệp nói: “`nginx -T` đã in `location /new/`, nên các worker đang phục vụ `/new/` theo cấu hình mới.”

**Gợi ý:** chưa đủ. Bản in phản ánh file Nginx đọc tại thời điểm chạy lệnh; worker có thể chưa reload. Cần kiểm tra reload và request sau triển khai.

### Bài tập 5 — Thiết kế checklist HTTPS

Nhóm vừa thêm `secure.example.test` với port 443. **Yêu cầu:** chọn ít nhất năm bước kiểm tra.

**Gợi ý đáp án:** xác định đúng binary/file; `nginx -t`; `nginx -T` xác nhận include, server_name, listener 443 và đường chứng chỉ; reload có kiểm soát; thử TLS với SNI/hostname hợp lệ; quan sát error log, status và thời gian phản hồi.

## 12. Ghi nhớ

1. **`nginx -t`** kiểm tra cú pháp cùng những điều kiện mở tệp/khởi tạo được chế độ test hỗ trợ; mã thoát là tín hiệu quan trọng trong tự động hóa.
2. **`nginx -T`** thực hiện kiểm tra và in tệp chính cùng các tệp include, giúp điều tra cấu hình bị thiếu, nạp trùng hoặc khác môi trường.
3. **Cấu hình hợp lệ không đồng nghĩa hoạt động đúng.** `server_name`, `location`, backend, TLS, WebSocket, gRPC, cache và rate limit cần được kiểm thử bằng lưu lượng thực.
4. **Bản dump không nhất thiết là cấu hình đang chạy** nếu file đã đổi nhưng service chưa reload; phải xác minh thay đổi sau reload.
5. **Bảo vệ đầu ra `-T`** vì có thể lộ token, đường dẫn nội bộ và các giá trị nhạy cảm được ghi trực tiếp trong cấu hình.

Quy trình áp dụng cho web server và reverse proxy Nginx: **kiểm tra bằng `nginx -t` → rà soát bằng `nginx -T` khi cần → reload có kiểm soát → thử endpoint, đọc log và theo dõi metric**. Đó là nền tảng để thay đổi virtual host, upstream, TLS/HTTPS và các chức năng mở rộng một cách có thể kiểm chứng.
