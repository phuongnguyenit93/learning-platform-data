# Cài Nginx hoặc Apache và triển khai website tĩnh

## Mục tiêu và phạm vi

Trong quản trị dịch vụ máy chủ Linux, một website “mở được trên trình duyệt” chưa đủ để coi là triển khai xong. Người quản trị cần biết tiến trình nào phục vụ, cấu hình nào đang có hiệu lực, tài khoản nào đọc nội dung và cách kiểm chứng sau mỗi thay đổi.

Sau bài này, bạn có thể:

- Chọn web server phù hợp và nhận biết bố cục cấu hình trên Ubuntu.
- Cài Nginx từ APT, phục vụ HTML/CSS trong một thư mục riêng.
- Kiểm tra cú pháp trước khi nạp lại cấu hình.
- Phân biệt lỗi dịch vụ, cổng mạng, chọn nhầm website và quyền truy cập tệp.
- Thu hồi website thử nghiệm mà không xóa dữ liệu hay làm mất cấu hình website khác.

Bài dùng **một ví dụ xuyên suốt với Nginx trên Ubuntu 24.04 LTS**, cài từ kho Ubuntu và quản lý bằng systemd. Apache được đối chiếu để bạn hiểu lựa chọn, không cần cài cả hai. Các lệnh bên dưới dành cho Bash trên máy Linux thực hành, không phải PowerShell. Đây là quy trình HTTP trong môi trường lab, chưa phải cấu hình hoàn chỉnh cho website công khai.

## 1. Website tĩnh cần những thành phần nào?

Website tĩnh gồm những tệp đã được tạo sẵn như HTML, CSS, JavaScript và ảnh. Web server đọc tệp rồi trả nội dung qua HTTP; không cần cơ sở dữ liệu hay tiến trình chạy PHP để thực hiện ví dụ này. JavaScript vẫn có thể chạy trên trình duyệt, nên “tĩnh” không có nghĩa là giao diện không tương tác.

Luồng xử lý có thể hình dung như sau:

~~~text
Tên website → địa chỉ IP → kết nối TCP tới cổng 80
                         → chọn website theo Host
                         → ánh xạ URI thành đường dẫn tệp
                         → kiểm tra quyền đọc → phản hồi HTTP
~~~

Có bốn cấu hình độc lập cần phân biệt:

1. **Phân giải tên:** máy khách phải tìm được IP của máy chủ.
2. **Cổng lắng nghe:** dịch vụ phải nhận kết nối tại IP/cổng đó.
3. **Website tương ứng:** web server phải chọn đúng cấu hình theo tên được yêu cầu.
4. **Nội dung và quyền:** đường dẫn phải đúng, tệp phải tồn tại và tiến trình phải đọc được.

Đặt tên trong cấu hình web server **không tự tạo bản ghi DNS**. Ngược lại, DNS trỏ đúng IP cũng không chứng minh máy chủ đang phục vụ đúng website.

Với HTTP, Nginx xét địa chỉ/cổng lắng nghe rồi đối chiếu trường `Host` với `server_name`. Nếu không có tên phù hợp, request có thể đi vào server mặc định của địa chỉ/cổng đó. Vì vậy, nhiều website có thể dùng chung cổng 80; không bắt buộc mỗi website dùng một cổng riêng. Xem [cơ chế xử lý request của Nginx](https://nginx.org/en/docs/http/request_processing.html).

## 2. Chọn Nginx hay Apache?

Cả hai đều phục vụ được website tĩnh. Ưu tiên công cụ đội vận hành đã quen, phù hợp với ứng dụng và cấu hình hiện có, thay vì mặc định rằng một công cụ luôn nhanh hơn trong mọi tình huống.

| Thành phần trên Ubuntu | Nginx | Apache HTTP Server |
| --- | --- | --- |
| Gói APT | `nginx` | `apache2` |
| Dịch vụ systemd | `nginx.service` | `apache2.service` |
| Cấu hình chính | `/etc/nginx/nginx.conf` | `/etc/apache2/apache2.conf` |
| Cấu hình website | Khối `server` | Khối `VirtualHost` |
| Tên website | `server_name` | `ServerName`, có thể thêm `ServerAlias` |
| Thư mục nội dung | `root` | `DocumentRoot` |
| Bật website theo bố cục Ubuntu | Tạo liên kết từ `sites-enabled` đến `sites-available` | Dùng `a2ensite` |
| Kiểm tra cấu hình | `sudo nginx -t` | `sudo apache2ctl configtest` |

Nginx có cấu hình tập trung, thuận tiện cho ví dụ phục vụ tệp trực tiếp trong bài. Apache phù hợp khi hệ thống hiện có dựa vào hệ sinh thái module và cấu hình Apache. Không sao chép nguyên chỉ thị của bên này sang bên kia.

Bố cục trên là của **gói Ubuntu**, không phải cam kết cho mọi bản phân phối hay bản tự biên dịch. Tài liệu Ubuntu mô tả [cài Apache2](https://ubuntu.com/server/docs/how-to/web-services/install-apache2/) và [cấu hình Apache2](https://ubuntu.com/server/docs/how-to/web-services/configure-apache2-settings/); tài liệu Apache mô tả [kiểm tra cú pháp bằng apachectl](https://httpd.apache.org/docs/2.4/programs/apachectl.html).

**Không cài cả Nginx và Apache chỉ để chạy bài này.** Nếu hai dịch vụ cùng muốn giữ một địa chỉ/cổng 80, một dịch vụ có thể không khởi động được. Trên máy đang vận hành, không tự dừng Apache hay dịch vụ khác để nhường cổng cho bài học.

## 3. Tình huống thực hành: trang tài liệu nội bộ

Bạn quản trị một máy Ubuntu lab và cần triển khai trang giới thiệu ngắn cho nhóm học Linux.

| Dữ kiện | Giá trị dùng xuyên suốt |
| --- | --- |
| Tên website lab | `docs.linux-lab.test` |
| Giao thức/cổng | HTTP, TCP 80 |
| Thư mục công khai | `/var/www/linux-lab/html` |
| Trang chính | `index.html` |
| Tệp giao diện | `assets/site.css` |
| Cấu hình website | `/etc/nginx/sites-available/linux-lab` |
| Liên kết bật website | `/etc/nginx/sites-enabled/linux-lab` |
| Access log | `/var/log/nginx/linux-lab.access.log` |
| Error log | `/var/log/nginx/linux-lab.error.log` |

Tên lab không có bản ghi DNS công khai. Lần kiểm tra đầu tiên chạy ngay trên máy chủ và dùng `curl --resolve` để gán tên này tới loopback. Sau khi kiểm tra tại chỗ thành công, mới kiểm tra từ máy khách.

### Điều kiện trước khi bắt đầu

- Dùng máy ảo hoặc máy lab thuộc quyền quản trị của bạn, có tài khoản được phép dùng `sudo`.
- Máy có systemd và truy cập được kho APT.
- Các đường dẫn `linux-lab` nêu trên chưa chứa website của người khác.
- Cổng TCP 80 chưa được dịch vụ khác sử dụng.
- Máy nằm trong mạng lab được kiểm soát. Gói Nginx trên Ubuntu có thể khởi động dịch vụ ngay khi cài và phục vụ trang mặc định, nên không cài thử trực tiếp trên máy công khai chưa được chuẩn bị.
- Không đặt khóa SSH, tệp `.env`, bản sao lưu, mã nguồn riêng tư hoặc dữ liệu cá nhân trong thư mục công khai.

Kiểm tra cổng trước:

~~~bash
sudo ss -ltnp '( sport = :80 )'
~~~

Nếu có dòng `LISTEN`, đọc tên tiến trình và xác định chủ sở hữu dịch vụ. Chỉ tiếp tục khi cổng đã được dành cho lab này; nếu không, dùng một máy lab khác. Đừng sửa bằng cách giết tiến trình đang giữ cổng.

## 4. Cài và xác minh dịch vụ

~~~bash
sudo apt update
sudo apt install nginx curl
sudo systemctl enable --now nginx
systemctl is-active nginx
systemctl is-enabled nginx
sudo systemctl status nginx --no-pager
~~~

Hai kiểm tra nhanh mong đợi lần lượt là `active` và `enabled`.

- **active** nói về trạng thái hiện tại.
- **enabled** nói về việc dịch vụ được cấu hình để khởi động theo cơ chế kích hoạt khi boot; riêng thao tác enable không đồng nghĩa khởi động ngay.
- `enable --now` kết hợp việc bật khởi động cùng hệ thống và khởi động dịch vụ ngay.

Nếu khởi động thất bại, dừng ở đây và đọc thông tin lỗi, không chuyển sang tạo website để che lấp vấn đề. Tham khảo [cài Nginx trên Ubuntu](https://ubuntu.com/server/docs/how-to/web-services/install-nginx/) và [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Bố cục cần nhận biết:

~~~text
/etc/nginx/nginx.conf             cấu hình chính, chứa các include
/etc/nginx/sites-available/       lưu cấu hình website
/etc/nginx/sites-enabled/         các cấu hình được bật theo bố cục gói Ubuntu
/var/www/html/                   nội dung website mặc định
/var/log/nginx/                  nhật ký
~~~

Trong bài, giữ website mặc định và tạo thêm website có tên riêng. Cách này tránh ghi đè trang có sẵn; request kiểm thử phải mang đúng tên lab.

## 5. Tạo nội dung và đặt quyền vừa đủ

### 5.1. Tạo thư mục

~~~bash
sudo install -d -o root -g root -m 0755 /var/www/linux-lab /var/www/linux-lab/html /var/www/linux-lab/html/assets
~~~

Tệp website là tài nguyên công khai, nhưng tiến trình phục vụ không cần quyền sửa chúng. Bài này chọn:

- Chủ sở hữu nội dung: `root:root`.
- Thư mục: `0755`, cho phép đọc danh sách và đi xuyên thư mục theo quyền tương ứng.
- Tệp HTML/CSS: `0644`, người dùng khác đọc được nhưng không ghi được.

Quyền `x` trên **thư mục** là quyền đi xuyên đường dẫn, không giống quyền chạy một tệp chương trình. Để đọc `/var/www/linux-lab/html/index.html`, tài khoản worker cần đi xuyên được các thư mục cha và đọc được tệp cuối cùng.

### 5.2. Tạo trang HTML và CSS

~~~bash
sudo tee /var/www/linux-lab/html/index.html >/dev/null <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Linux Lab</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <main>
    <h1>Linux Lab hoạt động</h1>
    <p>Website tĩnh được phục vụ bằng Nginx trên Ubuntu.</p>
    <p>Mã bản triển khai: lab-v1</p>
  </main>
</body>
</html>
EOF

sudo tee /var/www/linux-lab/html/assets/site.css >/dev/null <<'EOF'
body { font-family: sans-serif; margin: 3rem; color: #17324d; }
main { max-width: 48rem; }
h1 { color: #0b6b59; }
EOF

sudo chmod 0644 /var/www/linux-lab/html/index.html /var/www/linux-lab/html/assets/site.css
~~~

Dùng `sudo tee` vì thao tác mở tệp đầu ra cần quyền quản trị. Cách viết `sudo echo ... > /var/www/...` thường thất bại vì dấu chuyển hướng được shell hiện tại thực hiện, không được “nâng quyền” cùng echo.

Không dùng `chmod -R 777`. Nó cấp quyền ghi cho mọi người mà không giải thích được lỗi. Cũng không cần chuyển toàn bộ website cho tài khoản web server sở hữu.

### 5.3. Kiểm tra tài khoản đọc nội dung

Trên cấu hình Ubuntu thông thường, worker Nginx dùng `www-data`. Xem cấu hình thực tế thay vì suy đoán:

~~~bash
sudo nginx -T 2>&1 | grep -E '^user[[:space:]]'
namei -l /var/www/linux-lab/html/index.html
sudo -u www-data test -r /var/www/linux-lab/html/index.html && echo "Worker đọc được index.html"
sudo -u www-data test -r /var/www/linux-lab/html/assets/site.css && echo "Worker đọc được site.css"
~~~

Nếu chỉ thị `user` cho biết tài khoản khác, thay `www-data` bằng tài khoản đó khi kiểm tra. Phép thử này xác minh quyền đọc theo tài khoản, không thay thế việc gửi HTTP request thật.

`nginx -T` in cấu hình ra terminal. Không chia sẻ nguyên đầu ra nếu cấu hình có thông tin nội bộ. Ý nghĩa `-t` và `-T` được mô tả trong [tham số dòng lệnh Nginx](https://nginx.org/en/docs/switches.html).

## 6. Cấu hình website Nginx

Tạo tệp riêng, không sửa cấu hình mặc định của website khác:

~~~bash
sudo tee /etc/nginx/sites-available/linux-lab >/dev/null <<'EOF'
server {
    listen 80;
    listen [::]:80;

    server_name docs.linux-lab.test;
    root /var/www/linux-lab/html;
    index index.html;

    autoindex off;
    access_log /var/log/nginx/linux-lab.access.log;
    error_log /var/log/nginx/linux-lab.error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location ~ /\. {
        deny all;
    }
}
EOF
~~~

Dấu nháy trong `<<'EOF'` quan trọng: nó giữ nguyên `$uri` để **Nginx** xử lý, không để Bash thay bằng biến shell rỗng.

### Ý nghĩa các chỉ thị

| Chỉ thị | Vai trò trong lab |
| --- | --- |
| `listen 80` | Nhận HTTP trên cổng 80 qua IPv4 |
| `listen [::]:80` | Nhận trên địa chỉ IPv6; máy lab cần hỗ trợ IPv6 cho dòng này |
| `server_name` | Chọn website khi Host khớp tên lab |
| `root` | Thư mục nền để ánh xạ URI thành đường dẫn tệp |
| `index` | Tên tệp mặc định cho yêu cầu tới thư mục |
| `try_files` | Tìm tệp, rồi thư mục; không có thì trả 404 |
| `autoindex off` | Không tự liệt kê nội dung thư mục |
| `access_log`, `error_log` | Tách nhật ký của website lab |
| `location ~ /\.` | Chặn đường dẫn có thành phần bắt đầu bằng dấu chấm |

Ví dụ tự đối chiếu đường dẫn:

~~~text
URI /assets/site.css
root /var/www/linux-lab/html
→ tệp /var/www/linux-lab/html/assets/site.css
~~~

Không viết thêm `/assets` vào root của cấu hình này, nếu không đường dẫn có thể bị lặp. Không đổi `=404` thành `/index.html` theo thói quen: fallback đó có thể phù hợp với một số ứng dụng single-page, nhưng ở website tĩnh này sẽ che lỗi tệp bị thiếu.

Quy tắc chặn tệp ẩn chỉ là một lớp bảo vệ bổ sung. Tệp như `backup.zip` hoặc `config.txt` vẫn có thể bị phục vụ nếu bạn đặt chúng trong web root. Khi sau này bổ sung ACME với đường dẫn `.well-known`, cần thiết kế ngoại lệ riêng có chủ đích, không áp dụng máy móc quy tắc này.

Nginx giải thích ánh xạ root và kiểm tra tồn tại tệp trong [tài liệu core module](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files). Ubuntu giải thích bố cục server block và bật website trong [hướng dẫn cấu hình Nginx](https://ubuntu.com/server/docs/how-to/web-services/configure-nginx/).

### Bật cấu hình và nạp lại an toàn

~~~bash
sudo ln -s /etc/nginx/sites-available/linux-lab /etc/nginx/sites-enabled/linux-lab
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl status nginx --no-pager
~~~

Nếu `ln` báo tệp đã tồn tại, xem liên kết hiện có bằng `ls -l /etc/nginx/sites-enabled/linux-lab`; không thêm `-f` để ghi đè một cấu hình chưa xác định.

Kết quả kiểm tra cú pháp thành công thường có các thông báo như:

~~~text
syntax is ok
test is successful
~~~

Đây là ví dụ thông báo để đối chiếu, không phải kết quả đã chạy trên máy của bạn. Dấu `&&` bảo đảm chỉ yêu cầu reload khi `nginx -t` thành công.

**Reload khác restart:** reload yêu cầu Nginx nạp cấu hình mới và chuyển việc xử lý sang worker mới, trong khi worker cũ hoàn tất request đang phục vụ. Restart dừng rồi khởi động dịch vụ, có thể tạo khoảng gián đoạn. Sửa HTML/CSS không cần reload; sửa cấu hình Nginx thì cần kiểm tra rồi reload. Cơ chế này được mô tả trong [Nginx Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html).

`nginx -t` không chứng minh DNS, firewall, nội dung hay toàn bộ quyền truy cập đều đúng. Nó cũng không thay cho kiểm tra dịch vụ thực sự khởi động và trả request thành công.

## 7. Kiểm thử từ trong ra ngoài

### 7.1. Xác minh HTTP ngay trên máy chủ

~~~bash
curl --noproxy '*' --resolve docs.linux-lab.test:80:127.0.0.1 -sS -i http://docs.linux-lab.test/
curl --noproxy '*' --resolve docs.linux-lab.test:80:127.0.0.1 -sS -I http://docs.linux-lab.test/assets/site.css
curl --noproxy '*' --resolve docs.linux-lab.test:80:127.0.0.1 -sS -o /dev/null -w '%{http_code}\n' http://docs.linux-lab.test/khong-ton-tai.html
~~~

Đối chiếu kết quả mong đợi:

| Phép thử | Dấu hiệu đạt |
| --- | --- |
| GET trang chính | HTTP 200 và có chuỗi `Linux Lab hoạt động`, `lab-v1` trong nội dung |
| HEAD tệp CSS | HTTP 200, `Content-Type` là kiểu CSS thích hợp, thường là `text/css` |
| GET đường dẫn không tồn tại | HTTP 404, không trả HTML trang chủ với mã 200 |

`--resolve` chỉ gán tên và cổng cho lần chạy curl này; không sửa DNS của hệ thống. `--noproxy '*'` giúp phép thử đi trực tiếp, tránh proxy từ biến môi trường. Tùy chọn `-I` gửi HEAD để xem header; nó không chứng minh toàn bộ nội dung GET đúng. Xem [hướng dẫn curl](https://curl.se/docs/manpage.html#--resolve).

Bản Ubuntu thông thường đã include bảng MIME trong cấu hình chính. Nếu CSS trả kiểu nội dung sai, kiểm tra cấu hình có hiệu lực và `mime.types`; đừng xóa các include của gói chỉ để rút ngắn cấu hình.

**Không dùng riêng `curl http://127.0.0.1/` để kết luận website lab sai.** Request đó mang Host là IP nên có thể mở trang mặc định. Đây là kiểm tra dịch vụ khác với kiểm tra website có tên.

### 7.2. Kiểm tra socket và nhật ký

~~~bash
sudo ss -ltnp '( sport = :80 )'
sudo tail -n 20 /var/log/nginx/linux-lab.access.log
sudo tail -n 20 /var/log/nginx/linux-lab.error.log
~~~

Access log phải có các request bạn vừa gửi. Error log có thể rỗng khi không có lỗi. Không thấy request trong log của lab gợi ý rằng request chưa đến website này hoặc cấu hình log đang khác với dự kiến.

### 7.3. Kiểm thử từ máy khách trong mạng lab

Chỉ làm bước này khi cần máy khác truy cập. Giả sử máy chủ lab có IP **192.168.56.10**, máy khách truy cập được mạng đó. Đây là IP minh họa, phải thay bằng IP thực của máy chủ.

Trên máy khách có curl:

~~~bash
curl --noproxy '*' --connect-timeout 5 --max-time 10 --resolve docs.linux-lab.test:80:192.168.56.10 -sS -i http://docs.linux-lab.test/
~~~

Để xem bằng trình duyệt trong lab, có thể ánh xạ tên trong tệp hosts của **máy khách**:

~~~text
192.168.56.10 docs.linux-lab.test
~~~

Sau đó mở `http://docs.linux-lab.test/`. Không ánh xạ tên về 127.0.0.1 trên máy khách khác vì đó là chính máy khách, không phải máy chủ.

### 7.4. Mở firewall đúng phạm vi

Đầu tiên xem trạng thái trên máy chủ:

~~~bash
sudo ufw status verbose
~~~

Nếu UFW đang hoạt động và mạng lab thật là `192.168.56.0/24`, có thể cho phép riêng mạng đó tới HTTP:

~~~bash
sudo ufw allow proto tcp from 192.168.56.0/24 to any port 80
sudo ufw status numbered
~~~

Chỉ dùng dải IP này khi nó đúng với môi trường của bạn. Nếu UFW chưa hoạt động, bài này **không yêu cầu bật ngay**. Trước khi bật firewall qua SSH, phải bảo đảm có quy tắc cho phép đúng cổng quản trị và có cách truy cập khôi phục; nếu không có thể tự khóa phiên quản trị.

Quy tắc UFW không tự thay đổi firewall của nhà cung cấp cloud, router, NAT hay mạng máy ảo. Cần kiểm tra các lớp đó nếu HTTP tại máy chủ thành công nhưng máy khách không kết nối được. Tham khảo [firewall trên Ubuntu](https://ubuntu.com/server/docs/how-to/security/firewalls/).

## 8. Chẩn đoán theo dấu hiệu, không sửa ngẫu nhiên

| Dấu hiệu | Hướng kiểm tra trước |
| --- | --- |
| `nginx -t` báo lỗi | Đọc tệp và số dòng được báo; kiểm tra dấu chấm phẩy, ngoặc, đường dẫn include |
| Dịch vụ báo `failed` | Xem status/journal và xung đột cổng; không restart lặp lại |
| `Connection refused` | Kiểm tra IP/cổng và socket LISTEN; cũng có thể có thiết bị chủ động từ chối |
| Timeout từ máy khách | Xem đường mạng, IP, firewall máy chủ/cloud và chế độ mạng VM |
| HTTP 200 nhưng là trang mặc định | Xem Host, server_name, symlink và reload; request có thể vào default server |
| HTTP 403 | Xem error log, quyền đi xuyên thư mục, quyền đọc tệp hoặc thiếu index trong thư mục |
| HTTP 404 | So sánh URI với root, tên tệp, chữ hoa/thường và cấu hình try_files |
| HTML đúng nhưng CSS không tải | Kiểm tra URL CSS, HTTP status, Content-Type và cache trình duyệt |
| Nội dung cũ sau cập nhật | So sánh bản trên đĩa với GET bằng curl; xác định đúng website, rồi kiểm tra cache |

Các lệnh đọc trạng thái hữu ích:

~~~bash
sudo journalctl -u nginx -n 50 --no-pager
sudo nginx -t
sudo nginx -T
ls -l /etc/nginx/sites-enabled/
namei -l /var/www/linux-lab/html/index.html
~~~

Ví dụ suy luận trong cùng tình huống lab: trang chủ trả 200, còn `/assets/site.css` trả 404. Điều này cho thấy kết nối HTTP đã hoạt động, nhưng chưa chứng minh cấu hình đường dẫn tệp CSS đúng. Đối chiếu trực tiếp:

~~~text
HTML yêu cầu: /assets/site.css
Root đang dùng: /var/www/linux-lab/html
Tệp cần có: /var/www/linux-lab/html/assets/site.css
~~~

Nếu tệp thật nằm trong `html/asset/site.css`, sửa tên/thư mục hoặc URL cho khớp. Mở thêm cổng firewall không giải quyết được lỗi này.

Nếu error log ghi `Permission denied`, kiểm tra quyền và đường dẫn trước. Nếu quyền Unix đúng mà vẫn bị chặn, xem thêm ACL, chính sách AppArmor và journal theo bằng chứng. Không tắt AppArmor hay cấp quyền 777 như một “bước sửa lỗi chung”.

## 9. Thay đổi và thu hồi website có kiểm soát

### Cập nhật nội dung

Trong lab, sửa chuỗi `lab-v1` thành `lab-v2` trong HTML bằng trình soạn thảo có quyền phù hợp. Giữ lại bản nội dung cũ **ngoài web root** nếu cần quay lui.

Sau khi lưu:

1. Kiểm tra lại quyền đọc tệp.
2. Gửi GET với đúng tên website và tìm `lab-v2`.
3. Kiểm tra CSS và đường dẫn không tồn tại.
4. Không reload chỉ vì đổi nội dung HTML/CSS.
5. Với nhiều tệp liên quan, tránh chép dở dang trực tiếp vào website đang phục vụ; quy trình bản phát hành và chuyển đổi nguyên khối cần được thiết kế riêng khi đưa lên môi trường thật.

### Khi sửa cấu hình

Trước lần chỉnh sửa tiếp theo, sao lưu cấu hình lab vào thư mục chỉ quản trị viên truy cập:

~~~bash
sudo install -d -m 0700 /root/linux-lab-backup
sudo cp -a /etc/nginx/sites-available/linux-lab /root/linux-lab-backup/linux-lab.conf
~~~

Sau khi sửa, luôn chạy `sudo nginx -t && sudo systemctl reload nginx` rồi kiểm thử HTTP. Nếu kiểm thử chức năng thất bại dù cú pháp đúng, khôi phục tệp cấu hình đã sao lưu:

~~~bash
sudo cp -a /root/linux-lab-backup/linux-lab.conf /etc/nginx/sites-available/linux-lab
sudo nginx -t && sudo systemctl reload nginx
~~~

Chỉ thực hiện nếu bản sao lưu là cấu hình đã xác minh tốt. Không đặt bản sao cấu hình trong `sites-enabled`, nơi nó có thể bị include ngoài ý muốn.

### Tắt riêng website lab

Xác nhận đường dẫn dưới đây đúng là symlink đã tạo trong bài, rồi gỡ liên kết đó:

~~~bash
ls -l /etc/nginx/sites-enabled/linux-lab
sudo unlink /etc/nginx/sites-enabled/linux-lab
sudo nginx -t && sudo systemctl reload nginx
~~~

Nội dung và tệp cấu hình trong `sites-available` vẫn còn. Sau khi tắt, request tên lab có thể rơi vào website mặc định; không dùng kết quả đó để khẳng định nội dung lab còn được phục vụ.

Nếu đã thêm đúng quy tắc firewall của bài và không dịch vụ nào còn cần nó:

~~~bash
sudo ufw delete allow proto tcp from 192.168.56.0/24 to any port 80
~~~

Gỡ ánh xạ hosts trên máy khách nếu đã thêm. Không purge Nginx hoặc xóa `/var/www` vì chúng có thể đang được website khác sử dụng.

## 10. Ranh giới giữa hoàn thành lab và đưa lên môi trường thật

HTTP trong lab giúp quan sát từng lớp, nhưng không bảo vệ nội dung trên đường truyền. Trước khi công khai website, cần xử lý tối thiểu:

- DNS trỏ đúng IP và kiểm tra cả bản ghi IPv4/IPv6 nếu sử dụng.
- HTTPS với chứng chỉ hợp lệ, kế hoạch gia hạn và kiểm tra sau gia hạn.
- Chính sách cho tên không khớp thay vì vô tình lộ trang mặc định.
- Nội dung chỉ chứa tệp được phép công khai, quyền ghi giới hạn cho quy trình triển khai.
- Cập nhật bảo mật gói, sao lưu, giám sát tính sẵn sàng và dung lượng log.
- Quy trình quay lui được thử trước khi thay đổi trên máy thật.

Không coi `server_name` là cơ chế đăng nhập hay kiểm soát truy cập. Tên “nội bộ” không ngăn người khác yêu cầu website nếu họ có đường mạng tới máy chủ và gửi đúng Host.

Ubuntu cũng lưu ý về HTTPS khi chuyển từ cấu hình HTTP ban đầu sang hệ thống thực tế trong [hướng dẫn cấu hình Nginx](https://ubuntu.com/server/docs/how-to/web-services/configure-nginx/).

## 11. Tự kiểm tra kết quả

### Câu hỏi

1. Vì sao `is-active` trả active chưa đủ để khẳng định website sẽ hoạt động sau reboot?
2. Vì sao truy cập bằng IP có thể hiện trang mặc định dù website lab đã được cấu hình?
3. Với root của bài, URI `/assets/site.css` phải ánh xạ tới tệp nào?
4. Sửa CSS có cần reload không? Sửa server_name thì sao?
5. Vì sao worker không nên được cấp quyền ghi toàn bộ nội dung website?
6. Trang chủ 200 nhưng một ảnh 404: nên bắt đầu ở firewall hay ánh xạ URI?

### Đối chiếu

1. Trạng thái đang chạy khác với cấu hình khởi động; kiểm tra thêm enabled và cơ chế kích hoạt dịch vụ.
2. Host là IP không khớp tên lab nên có thể chọn default server.
3. `/var/www/linux-lab/html/assets/site.css`.
4. CSS không cần reload; sửa cấu hình cần kiểm tra cú pháp rồi reload.
5. Quyền ghi không cần thiết cho việc phục vụ tệp và làm tăng tác hại nếu tiến trình bị xâm phạm.
6. Bắt đầu từ URI, tên tệp, root và log. Request đã nhận phản hồi HTTP nên không có bằng chứng rằng mở thêm cổng sẽ sửa được ảnh.

### Checklist nghiệm thu lab

- [ ] Dịch vụ active và được cấu hình khởi động theo yêu cầu.
- [ ] Không xung đột cổng với dịch vụ khác.
- [ ] Nội dung lab nằm trong thư mục riêng; không có dữ liệu bí mật.
- [ ] Worker đọc được nội dung nhưng không cần quyền ghi.
- [ ] Cấu hình được bật bằng đúng symlink, kiểm tra cú pháp thành công.
- [ ] GET đúng tên trả 200 và đúng dấu nhận diện lab-v1 hoặc lab-v2.
- [ ] CSS trả 200 và kiểu nội dung đúng; đường dẫn không có trả 404.
- [ ] Đã xem access log và biết tìm error log.
- [ ] Nếu cần truy cập từ xa, đã kiểm tra từ máy khách và chỉ mở phạm vi mạng cần thiết.
- [ ] Biết khôi phục cấu hình và tắt riêng website lab.

**Nguyên tắc cần nhớ:** tách bốn việc “dịch vụ đang chạy”, “cổng truy cập được”, “đúng website được chọn” và “đúng nội dung được trả”. Kiểm chứng lần lượt giúp bạn sửa đúng lớp, tránh biến một lỗi nhỏ thành thay đổi rủi ro trên toàn máy chủ.

