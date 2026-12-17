# Quản lý cấu hình, quyền thư mục và nhật ký máy chủ web

## 1. Mục tiêu và phạm vi

Trong chương **Dịch vụ máy chủ**, việc giữ tiến trình web ở trạng thái chạy mới chỉ là bước đầu. Quản trị viên còn phải biết cấu hình nào đang có hiệu lực, tiến trình được đọc hoặc ghi ở đâu, và bằng chứng nào giải thích một yêu cầu HTTP thất bại.

Bài học sử dụng **Ubuntu Server 24.04 LTS, Apache HTTP Server 2.4 cài bằng APT và systemd**. Các ví dụ dành cho máy ảo thực hành do bạn quản trị, không phải lệnh để áp dụng hàng loạt lên máy chủ đang phục vụ người dùng. Không dùng đường dẫn hay cú pháp của Nginx thay cho Apache.

Sau bài học, bạn có thể:

- Phân biệt cấu hình lưu trên đĩa, cấu hình đã được bật và cấu hình tiến trình đang sử dụng.
- Tách quyền quản trị cấu hình, quyền triển khai nội dung và quyền chạy dịch vụ.
- Chẩn đoán lỗi truy cập bằng cả quyền Linux lẫn quy tắc HTTP của Apache.
- Đối chiếu access log, error log và nhật ký systemd.
- Kiểm tra xoay vòng nhật ký mà không xóa hay xoay cưỡng bức toàn bộ log.
- Thực hiện một thay đổi nhỏ có kiểm tra, xác nhận và đường lui.

Các kết quả trong bài là **kết quả kỳ vọng để người học tự kiểm chứng**, không phải báo cáo rằng lệnh đã được chạy trên máy của bạn.

## 2. Ba lớp cần kiểm tra cùng nhau

Một yêu cầu lấy tệp tĩnh đi qua mô hình sau:

```text
curl / trình duyệt
        |
        v
địa chỉ Listen + cổng TCP
        |
        v
VirtualHost được chọn theo địa chỉ/cổng và Host
        |
        v
quy tắc Apache: DocumentRoot, Directory, Require, Options
        |
        v
quyền Linux trên từng thư mục cha và tệp đích
        |
        v
nội dung HTTP + access log; chẩn đoán liên quan trong error log
```

Từ mô hình này, cần tránh ba kết luận vội:

1. **Dịch vụ active chưa chứng minh trang hoạt động.** Tiến trình có thể chạy nhưng chọn nhầm virtual host hoặc không đọc được tệp.
2. **Tệp có quyền đọc chưa đủ.** Tiến trình cần đi qua được các thư mục cha và được quy tắc Apache cho phép.
3. **Một dòng HTTP 403 chưa xác định nguyên nhân.** Đó có thể là quyền Linux, quy tắc truy cập của Apache hoặc việc không cho liệt kê thư mục.

Nhật ký systemd bổ sung góc nhìn về khởi động, reload và lỗi tiến trình. Nó không tự động thay thế access log mà Apache đã được cấu hình ghi ra tệp.

## 3. Quản lý cấu hình đúng vị trí

### 3.1. Bố cục Apache trên Ubuntu

| Vị trí | Vai trò |
| --- | --- |
| `/etc/apache2/apache2.conf` | Cấu hình chính, kết hợp các phần cấu hình khác |
| `/etc/apache2/ports.conf` | Khai báo địa chỉ/cổng lắng nghe theo bố cục gói |
| `/etc/apache2/envvars` | Biến môi trường dùng bởi công cụ khởi chạy của gói |
| `sites-available/`, `sites-enabled/` | Định nghĩa virtual host và các liên kết kích hoạt |
| `conf-available/`, `conf-enabled/` | Đoạn cấu hình dùng chung và các liên kết kích hoạt |
| `mods-available/`, `mods-enabled/` | Khai báo nạp mô-đun và phần được kích hoạt |

Các đường dẫn tương đối trong bảng nằm dưới `/etc/apache2/`. Bố cục này thuộc gói Ubuntu; tài liệu Apache upstream có thể minh họa bằng `/usr/local/apache2/`, không nên sao chép đường dẫn đó một cách máy móc. [Nguồn: Ubuntu, bố cục cài đặt Apache2](https://ubuntu.com/server/docs/how-to/web-services/install-apache2/).

Quản lý tệp nguồn trong `*-available`; dùng các công cụ của gói để bật hoặc tắt:

```bash
sudo a2ensite web-lab.conf
sudo a2dissite web-lab.conf
sudo a2enconf web-lab-listen
sudo a2disconf web-lab-listen
```

Đây là các thao tác thay đổi liên kết kích hoạt, không phải bốn lệnh cần chạy liền nhau. Chọn thao tác phù hợp rồi kiểm tra và reload. Riêng `a2dissite` không xóa nội dung website hay tệp cấu hình nguồn. [Nguồn: Ubuntu, a2ensite và a2dissite](https://manpages.ubuntu.com/manpages/noble/man8/a2ensite.8.html).

### 3.2. Đọc cấu hình trước khi sửa

Trên máy thực hành đã cài Apache, bắt đầu bằng:

```bash
apache2ctl -v
sudo systemctl status apache2 --no-pager
sudo apache2ctl configtest
sudo apache2ctl -S
sudo apache2ctl -M
sudo ls -l /etc/apache2/sites-enabled/ /etc/apache2/conf-enabled/
```

- `configtest` kiểm tra việc phân tích cấu hình.
- `-S` giúp đối chiếu virtual host, địa chỉ/cổng và tệp khai báo.
- `-M` liệt kê các mô-đun mà cấu hình trên đĩa sẽ nạp.

Các lệnh kiểm tra này không chứng minh tiến trình đang chạy đã nhận bản chỉnh sửa mới nhất. Sau khi sửa tệp mà chưa reload, trạng thái trên đĩa và trạng thái đang phục vụ có thể khác nhau.

Khi sửa cấu hình có sẵn, lưu bản trước thay đổi ở nơi chỉ quản trị viên truy cập và **ngoài các thư mục được Include**. Không bỏ một bản sao có đuôi `.conf` vào `sites-enabled` để “dự phòng”: nó có thể được đọc như cấu hình thật. Ghi lại mục đích thay đổi, tệp bị tác động và cách kiểm tra thành công. Không đưa khóa riêng TLS hoặc mật khẩu vào kho mã nguồn thông thường.

### 3.3. Kiểm tra, reload, xác nhận

Với dịch vụ đang chạy, quy trình thông thường là:

```bash
sudo apache2ctl configtest && sudo systemctl reload apache2
sudo systemctl status apache2 --no-pager
sudo journalctl -u apache2 --since '-10 min' --no-pager
```

Chỉ reload khi kiểm tra cấu hình thành công. Sau đó vẫn phải gửi yêu cầu HTTP tới đúng website và kiểm tra nhật ký. Kiểm tra cú pháp không đảm bảo đường dẫn dữ liệu, backend hay kết quả nghiệp vụ đều đúng. Apache có cơ chế graceful để tiếp nhận cấu hình mà không hủy ngay các kết nối đang xử lý. [Nguồn: Apache, giao diện apachectl](https://httpd.apache.org/docs/2.4/programs/apachectl.html).

Phân biệt:

| Thao tác | Khi dùng |
| --- | --- |
| `systemctl reload apache2` | Yêu cầu dịch vụ đọc lại cấu hình theo cơ chế reload mà unit hỗ trợ |
| `systemctl restart apache2` | Dừng rồi khởi động lại; có thể gián đoạn dịch vụ |
| `systemctl daemon-reload` | Đọc lại định nghĩa unit của systemd, không thay cho reload cấu hình website |

Không dùng restart như phản xạ đầu tiên khi chưa biết lỗi nằm ở đâu. Nếu dịch vụ đang dừng, lệnh reload không thay cho start. [Nguồn: systemd, systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 4. Thiết kế quyền thư mục theo vai trò

### 4.1. Tách ba nhóm dữ liệu

**Cấu hình dịch vụ:** quản trị viên sửa; tiến trình web không được ghi vào cấu hình, tệp nạp mô-đun hay thư mục cha của chúng.

**Nội dung được xuất bản:** tài khoản triển khai hoặc quản trị viên cập nhật; tiến trình web thường chỉ cần đọc. Trong lab này, root sở hữu nội dung để giảm số tài khoản cần thiết.

**Dữ liệu phát sinh:** nếu ứng dụng có upload, cache hoặc session thì cấp quyền ghi riêng cho đúng thư mục đó. Không mở quyền ghi toàn bộ cây mã nguồn chỉ vì một thư mục upload cần ghi.

Apache thường có tiến trình cha được khởi động bằng quyền root và các tiến trình phục vụ yêu cầu chạy bằng tài khoản ít quyền hơn. Không đổi tài khoản phục vụ thành root để chữa lỗi truy cập. Cấu hình và thư mục nhật ký cần được bảo vệ khỏi việc sửa bởi tài khoản không có thẩm quyền. [Nguồn: Apache, bảo vệ ServerRoot và cấu hình](https://httpd.apache.org/docs/2.4/misc/security_tips.html#serverroot).

### 4.2. Quyền trên tệp khác quyền trên thư mục

- Với **tệp**, `r` cho đọc nội dung, `w` cho sửa nội dung, `x` liên quan thực thi.
- Với **thư mục**, `r` cho đọc danh sách tên; `x` cho tra cứu/đi qua; `w` kết hợp với quyền cần thiết cho phép thay đổi các mục trong thư mục.
- Muốn đọc `/srv/www/web-lab/public/index.html`, tiến trình phải có quyền tra cứu trên từng thư mục cha và quyền đọc tệp cuối.

Một tệp HTML có mode `0640` vẫn có thể truy cập thất bại nếu thư mục cha chặn `www-data`. [Nguồn: Linux man-pages, phân giải đường dẫn](https://man7.org/linux/man-pages/man7/path_resolution.7.html).

Dùng mô hình sau cho lab tĩnh, không coi đây là bộ mode bắt buộc cho mọi ứng dụng:

| Đối tượng | Chủ sở hữu:nhóm | Mode trong lab | Ý nghĩa |
| --- | --- | --- | --- |
| Cấu hình mới dưới `/etc/apache2/` | `root:root` | `0644` | Chỉ root được sửa; không chứa bí mật |
| `/srv/www/web-lab/` và `public/` | `root:www-data` | `0750` | Worker đọc/đi qua, không ghi |
| `public/index.html` | `root:www-data` | `0640` | Worker đọc, không sửa |
| Hai tệp nhật ký riêng của lab | `root:adm` | `0640` | Root ghi; nhóm quản trị nhật ký đọc |

`www-data` là tài khoản/nhóm được giả định theo cấu hình gói Ubuntu của lab. Kiểm tra máy thật thay vì suy luận chỉ từ tên dịch vụ:

```bash
grep -E '^export APACHE_RUN_(USER|GROUP)=' /etc/apache2/envvars
ps -eo user,group,pid,ppid,args | grep '[a]pache2'
```

Không dùng `chmod -R 777` hay `chown -R www-data /etc/apache2`. Cũng không áp một mode duy nhất cho mọi tệp và thư mục: `0644` không cho đi qua thư mục; `0755` không cần thiết cho tệp HTML.

### 4.3. Kiểm tra quyền thực tế

```bash
namei -l /srv/www/web-lab/public/index.html
stat -c '%U:%G %a %n' /srv/www/web-lab/public/index.html
sudo -u www-data test -r /srv/www/web-lab/public/index.html
echo $?
sudo -u www-data test -w /srv/www/web-lab/public
echo $?
```

Sau khi lab được thiết lập đúng, lần kiểm tra đọc trả `0`; lần kiểm tra ghi trả `1`. Chạy `echo $?` ngay sau lệnh cần xem mã thoát.

Nếu kết quả khác dự kiến, kiểm tra thêm ACL nếu máy đang sử dụng ACL, liên kết tượng trưng và điểm gắn kết. Phép thử bằng `sudo -u` kiểm tra khả năng truy cập theo tài khoản, nhưng không tái tạo đầy đủ môi trường giới hạn của dịch vụ. Nếu có bằng chứng AppArmor hoặc giới hạn systemd từ chối truy cập, sửa chính sách ở đúng phạm vi được phép; không tắt cơ chế bảo vệ toàn hệ thống để thử cho nhanh.

## 5. Thực hành cục bộ: một website tĩnh có log riêng

### 5.1. Điều kiện và thiết kế

Dùng một máy ảo Ubuntu thử nghiệm đã có `apache2` và `curl`, có quyền sudo, không có website sản xuất. Apache đang chạy, cấu hình hiện tại kiểm tra thành công, tài khoản worker là `www-data`.

Thiết kế tự xây dựng cho bài thực hành:

| Thuộc tính | Giá trị |
| --- | --- |
| Tên website | `web-lab.test` |
| Địa chỉ phục vụ | `127.0.0.1:8080`, chỉ trên máy ảo |
| DocumentRoot | `/srv/www/web-lab/public` |
| Tệp cấu hình website | `/etc/apache2/sites-available/web-lab.conf` |
| Đoạn Listen | `/etc/apache2/conf-available/web-lab-listen.conf` |
| Nhật ký | `/var/log/apache2/web-lab-access.log`, `web-lab-error.log` |

**Không mở cổng firewall hoặc NAT cho bài này.** Binding loopback chỉ áp dụng cho listener vừa tạo. Những listener khác như `:80` hoặc `:443` có sẵn vẫn giữ nguyên; lab không làm chúng tự chuyển sang loopback. Thực hành trong VM cô lập và kiểm tra toàn bộ listener nếu cần đánh giá phạm vi tiếp cận.

Trước khi viết tệp:

```bash
sudo apache2ctl configtest
sudo apache2ctl -S
sudo ss -ltnp
sudo grep -R -nE '^[[:space:]]*Listen[[:space:]]' /etc/apache2/
sudo ls -ld /srv /srv/www /var/log/apache2
```

Cổng 8080 phải chưa bị dùng và chưa có khai báo Listen trùng/chồng lấn trong cấu hình. `/srv/www` có thể chưa tồn tại. Nếu đã tồn tại, xác nhận nó là thư mục quản trị hợp lệ, không phải symlink và không bị người không tin cậy sửa.

Các đường dẫn mang tên `web-lab` trong bảng phải chưa tồn tại, kể cả symlink và tệp log cũ. **Nếu đã tồn tại, dừng để kiểm tra quyền sở hữu bài thực hành; không ghi đè.** Các lệnh tạo tệp rỗng bên dưới chỉ dành cho lần thiết lập đầu tiên và có thể làm mất nội dung nếu chạy lại với tệp đã có.

### 5.2. Tạo nội dung với quyền chỉ đọc cho worker

Nếu `/srv/www` chưa tồn tại, tạo thư mục cha:

```bash
sudo install -d -o root -g root -m 0755 /srv/www
```

Sau đó tạo riêng hai thư mục của website:

```bash
sudo install -d -o root -g www-data -m 0750 /srv/www/web-lab
sudo install -d -o root -g www-data -m 0750 /srv/www/web-lab/public
sudo install -o root -g www-data -m 0640 /dev/null /srv/www/web-lab/public/index.html

sudo tee /srv/www/web-lab/public/index.html >/dev/null <<'HTML'
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Web lab</title></head>
<body><h1>Web lab hoạt động</h1></body>
</html>
HTML
```

Việc tạo tệp trước bằng `install` đặt quyền ngay từ đầu. `tee` cập nhật nội dung tệp đó, không cần cho `www-data` quyền ghi. Kiểm tra đường dẫn và phép thử đọc/ghi ở mục 4.3 trước khi đi tiếp.

Không đặt file sao lưu cấu hình, `.env`, khóa riêng hay bản dump cơ sở dữ liệu trong DocumentRoot. Quyền đọc của hệ điều hành không phân biệt “tệp công khai” với “bí mật ứng dụng”; web server có thể xuất bản nhầm một tệp đọc được nếu cấu hình ánh xạ tới nó.

### 5.3. Chuẩn bị log và cấu hình

Kiểm tra `/var/log/apache2` vẫn thuộc quản trị của root, không có quyền ghi cho worker hoặc tài khoản triển khai. Giữ nguyên quyền thư mục do gói thiết lập; không đổi cả cây log thành `www-data`.

Tạo hai tệp log mới của lab:

```bash
sudo install -o root -g adm -m 0640 /dev/null /var/log/apache2/web-lab-access.log
sudo install -o root -g adm -m 0640 /dev/null /var/log/apache2/web-lab-error.log
```

Apache mở log qua cơ chế của dịch vụ; worker không cần được cấp quyền tạo tệp trong thư mục log. Người có thể sửa thư mục nhật ký có thể gây rủi ro đặc quyền, không chỉ làm sai số liệu giám sát. [Nguồn: Apache, cảnh báo an toàn cho log](https://httpd.apache.org/docs/2.4/logs.html#security).

Tạo listener riêng:

```bash
sudo tee /etc/apache2/conf-available/web-lab-listen.conf >/dev/null <<'APACHE'
Listen 127.0.0.1:8080
APACHE
```

`Listen` tạo nơi tiếp nhận kết nối; khai báo `VirtualHost` một mình không tạo listener. Chỉ khai báo listener này một lần. [Nguồn: Apache, Listen](https://httpd.apache.org/docs/2.4/mod/mpm_common.html#listen).

Tạo virtual host:

```bash
sudo tee /etc/apache2/sites-available/web-lab.conf >/dev/null <<'APACHE'
<VirtualHost 127.0.0.1:8080>
    ServerName web-lab.test
    DocumentRoot /srv/www/web-lab/public
    DirectoryIndex index.html

    <Directory /srv/www/web-lab/public>
        Options None
        AllowOverride None
        Require local
    </Directory>

    ErrorLog ${APACHE_LOG_DIR}/web-lab-error.log
    CustomLog ${APACHE_LOG_DIR}/web-lab-access.log combined
    LogLevel warn
</VirtualHost>
APACHE

sudo chown root:root /etc/apache2/conf-available/web-lab-listen.conf /etc/apache2/sites-available/web-lab.conf
sudo chmod 0644 /etc/apache2/conf-available/web-lab-listen.conf /etc/apache2/sites-available/web-lab.conf
```

Dấu nháy trong `<<'APACHE'` giữ nguyên chuỗi `${APACHE_LOG_DIR}` khi shell ghi tệp. Apache trên Ubuntu sẽ xử lý biến cấu hình này qua môi trường của gói, thay vì shell thay nó bằng một giá trị rỗng.

Ý nghĩa của các lựa chọn:

- `DocumentRoot` chỉ trỏ tới phần công khai; `<Directory>` áp quy tắc cho đường dẫn hệ thống tệp.
- `Options None` không bật liệt kê thư mục, CGI hay các tính năng tùy chọn khác trong phạm vi đó.
- `AllowOverride None` giữ cấu hình trong tệp quản trị thay vì cho `.htaccess` ghi đè. Cần đối chiếu cả `AllowOverrideList` nếu hệ thống đã tùy biến nó. [Nguồn: Apache Core, Directory, Options và AllowOverride](https://httpd.apache.org/docs/2.4/mod/core.html).
- `Require local` chỉ cho phép các yêu cầu được Apache nhận diện là từ máy cục bộ. Đây là kiểm soát HTTP bổ sung cho binding loopback, không phải cơ chế đăng nhập hay ranh giới cách ly giữa các tài khoản trên cùng máy. [Nguồn: Apache, Require local](https://httpd.apache.org/docs/2.4/mod/mod_authz_host.html#reqlocal).
- `ErrorLog` và `CustomLog` đặt log riêng cho website; `combined` sử dụng định dạng được cấu hình trong gói Ubuntu. [Nguồn: Ubuntu, cấu hình log của Apache2](https://ubuntu.com/server/docs/how-to/web-services/configure-apache2-settings/).

### 5.4. Bật, kiểm tra và thử HTTP

```bash
sudo a2enconf web-lab-listen
sudo a2ensite web-lab.conf
sudo apache2ctl configtest
sudo apache2ctl -S
```

Chỉ tiếp tục nếu không có lỗi cấu hình và `-S` thể hiện website đúng ở `127.0.0.1:8080`. Nếu có lỗi, sửa đúng dòng được báo; chưa reload.

```bash
sudo apache2ctl configtest && sudo systemctl reload apache2
sudo systemctl status apache2 --no-pager
sudo ss -ltnp
curl --noproxy '*' --resolve web-lab.test:8080:127.0.0.1 -i http://web-lab.test:8080/
```

`--resolve` cho curl kết nối tới địa chỉ cục bộ nhưng vẫn gửi tên website đúng, không cần chỉnh DNS hay `/etc/hosts`. `--noproxy '*'` tránh chuyển yêu cầu lab qua proxy lấy từ môi trường. [Nguồn: tài liệu curl, resolve và noproxy](https://curl.se/docs/manpage.html).

Kỳ vọng:

- Listener mới là `127.0.0.1:8080`, không phải `0.0.0.0:8080`.
- HTTP trả `200` và nội dung “Web lab hoạt động”.
- Access log riêng có bản ghi cho yêu cầu vừa gửi.

Tạo thêm một yêu cầu tới tài nguyên không tồn tại:

```bash
curl --noproxy '*' --resolve web-lab.test:8080:127.0.0.1 -i http://web-lab.test:8080/khong-ton-tai

sudo tail -n 10 /var/log/apache2/web-lab-access.log
sudo tail -n 20 /var/log/apache2/web-lab-error.log
```

Yêu cầu thứ hai dự kiến trả `404`. Một 404 thông thường không nhất thiết tạo dòng trong error log ở mức `warn`; dùng access log để xác nhận mã phản hồi. Không coi việc error log chưa tăng là bằng chứng Apache không nhận yêu cầu.

### 5.5. Gây một lỗi quyền nhỏ rồi phục hồi

Chỉ làm trên tệp lab vừa tạo:

```bash
sudo chmod 0600 /srv/www/web-lab/public/index.html
curl --noproxy '*' --resolve web-lab.test:8080:127.0.0.1 -i http://web-lab.test:8080/index.html
sudo tail -n 10 /var/log/apache2/web-lab-error.log
sudo chmod 0640 /srv/www/web-lab/public/index.html
curl --noproxy '*' --resolve web-lab.test:8080:127.0.0.1 -i http://web-lab.test:8080/index.html
```

Khi mode là `0600`, root còn đọc được nhưng worker `www-data` không còn đọc được. Trên cấu hình lab này, dự kiến nhận `403` và chẩn đoán từ chối truy cập liên quan trong error log. Sau khi trả về `0640`, dự kiến trở lại `200`.

Không cần reload Apache để áp dụng thay đổi mode của tệp tĩnh. Nếu bị gián đoạn trước bước khôi phục, trả lại `0640` ngay. Bài thử chứng minh cần kiểm tra bằng tài khoản dịch vụ và HTTP, thay vì chỉ dùng `sudo cat` rồi kết luận tệp “đọc được”.

## 6. Đọc nhật ký để trả lời đúng câu hỏi

### 6.1. Chọn nguồn phù hợp

| Câu hỏi | Nguồn bắt đầu |
| --- | --- |
| Dịch vụ có khởi động/reload được không? | `systemctl status`, `journalctl -u apache2` |
| Yêu cầu đã nhận mã HTTP nào? | Access log của virtual host |
| Vì sao không mở được tệp hoặc bị quy tắc truy cập từ chối? | Error log của virtual host, đôi khi error log chung |
| Có lỗi tiến trình hoặc hệ thống khi dịch vụ không lên? | Journal của unit và log hệ thống liên quan |
| Có tắc nghẽn vì hết dung lượng hoặc inode? | Error log kết hợp `df -h`, `df -i` |

Lọc journal theo dịch vụ và cửa sổ thời gian để tránh đọc lẫn sự kiện cũ:

```bash
sudo journalctl -u apache2 --since '-15 min' --no-pager
sudo journalctl -u apache2 -b -n 50 --no-pager
```

`-u` chọn unit, `-b` giới hạn lần khởi động hiện tại, `-n` giới hạn số bản ghi cuối. Quyền đọc journal được quản lý riêng; dùng sudo cho thao tác quản trị thay vì cấp rộng quyền đọc nhật ký của cả hệ thống. [Nguồn: systemd, journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### 6.2. Hiểu access log

Một bản ghi minh họa theo dạng combined:

```text
127.0.0.1 - - [01/Jun/2026:10:20:30 +0000] "GET /index.html HTTP/1.1" 200 151 "-" "curl/lab"
```

Đây là dữ liệu minh họa, không phải dòng bắt buộc khớp từng ký tự với máy thực hành.

Đọc lần lượt: địa chỉ client, các trường định danh có thể là `-`, thời điểm có múi giờ, dòng yêu cầu, mã HTTP cuối cùng, số byte thân phản hồi, Referer và User-Agent. Kích thước phụ thuộc nội dung thực tế. Khi tùy biến format, `%>s` biểu thị trạng thái cuối, `%b` là kích thước thân phản hồi và `%D` là thời gian xử lý tính bằng microsecond. Không diễn giải `%D` như mili giây. [Nguồn: Apache mod_log_config](https://httpd.apache.org/docs/2.4/mod/mod_log_config.html#formats).

Địa chỉ trong log có thể là reverse proxy thay vì người dùng cuối. Không tự tin dùng `X-Forwarded-For` làm danh tính đáng tin cậy nếu chưa cấu hình và xác minh chuỗi proxy được tin cậy.

### 6.3. Hiểu error log và mức ghi

Error log thường có thời điểm, mô-đun, mức nghiêm trọng, thông tin tiến trình/client khi có và thông điệp chẩn đoán. Đọc đường dẫn và loại lỗi, không chỉ tìm từ “error”. Một thông báo từ chối do cấu hình khác với lỗi hệ điều hành không cho đọc tệp.

Chỉ tăng mức ghi cho đúng mô-đun khi có giả thuyết chẩn đoán, trong thời gian ngắn, rồi trả về mức vận hành. Không bật debug toàn máy vô thời hạn: log lớn hơn chưa chắc giúp chẩn đoán tốt hơn và có thể lộ thêm dữ liệu.

Nhật ký có thể chứa URL, địa chỉ IP, chuỗi truy vấn và thông tin do client gửi. Không ghi token hoặc mật khẩu vào URL; hạn chế người đọc, đặt thời hạn lưu và che dữ liệu nhạy cảm trước khi chia sẻ. Xem chuỗi trong log là **dữ liệu không tin cậy**: không sao chép nó thành lệnh shell để chạy.

## 7. Xoay vòng nhật ký và kiểm soát dung lượng

### 7.1. Kiểm tra chính sách hiện hữu trước khi thêm chính sách mới

Trong lab dùng gói Ubuntu, kiểm tra:

```bash
sudo cat /etc/logrotate.d/apache2
sudo logrotate --debug /etc/logrotate.conf
systemctl status logrotate.timer --no-pager
```

Nếu không có timer hoạt động, kiểm tra cơ chế lập lịch thực tế của máy, chẳng hạn cron. Timer không tồn tại hoặc không hoạt động chưa đủ để kết luận rằng log không được xoay.

Đối chiếu các điểm sau:

- Mẫu đường dẫn có bao phủ hai tệp `web-lab-*.log` không? Với rule `/var/log/apache2/*.log`, chúng đã được bao phủ.
- Tệp mới sau rotation có đúng owner, group và mode không?
- Chính sách lưu bao nhiêu bản, nén khi nào, bỏ qua log rỗng hay log thiếu thế nào?
- Thao tác sau rotation có yêu cầu Apache mở lại log một cách phù hợp không?
- Có rule khác chồng lấn cùng tệp không?

Không tạo thêm rule `web-lab-*.log` nếu rule của gói đã bao phủ. Không tự đổi cấu hình rotation của mọi website để phục vụ một bài thực hành.

### 7.2. Hiểu các lựa chọn quan trọng

| Lựa chọn | Cách hiểu |
| --- | --- |
| `daily` | Điều kiện xoay theo ngày; vẫn cần lịch chạy logrotate |
| `rotate 14` | Giữ tối đa 14 bản đã xoay theo rule, không luôn tương đương đúng 14 ngày |
| `compress` | Nén các bản được xoay theo chính sách |
| `delaycompress` | Hoãn nén bản mới xoay sang chu kỳ sau |
| `create 0640 root adm` | Tạo tệp log mới với mode và chủ sở hữu chỉ định |
| `postrotate` | Chạy thao tác sau xoay, thường để dịch vụ mở lại log |

`--debug` chỉ mô phỏng quyết định, không sửa log hoặc state file; nó không xác minh rằng script sau xoay đã thực sự chạy thành công. Các ngưỡng dung lượng cũng chỉ được xét khi logrotate được gọi, không phải giám sát liên tục. [Nguồn: tài liệu upstream logrotate](https://github.com/logrotate/logrotate/blob/main/logrotate.8.in).

Đổi tên tệp log không tự chuyển mọi lần ghi mới sang tệp mới: tiến trình có thể còn giữ file descriptor của tệp cũ. Cần cơ chế mở lại log phù hợp; không dùng việc xóa tệp như cách “giải phóng chắc chắn”. [Nguồn: Apache, xoay vòng log](https://httpd.apache.org/docs/2.4/logs.html#rotation).

Không dùng `logrotate -f /etc/logrotate.conf` trên máy dùng chung chỉ để thử một website. Nó có thể cưỡng bức rotation của nhiều dịch vụ khác.

### 7.3. Khi phân vùng log gần đầy

Bắt đầu bằng các phép đo:

```bash
df -h /var/log/apache2
df -i /var/log/apache2
sudo du -sh /var/log/apache2
sudo ls -lh /var/log/apache2/
```

Phân biệt hết byte với hết inode. Xem log nào tăng bất thường, rule rotation có chạy không và lỗi có đang lặp liên tục không. Giữ lại bằng chứng cần thiết; xử lý nguyên nhân và điều chỉnh lưu trữ theo chính sách đã duyệt, không xóa cả thư mục log hay làm rỗng mọi tệp để che triệu chứng.

## 8. Quy trình chẩn đoán ngắn, không phá cấu hình

| Triệu chứng | Việc kiểm tra trước | Tránh làm ngay |
| --- | --- | --- |
| Không kết nối được | Unit, `ss -ltnp`, địa chỉ/cổng và lỗi bind | Mở mọi cổng firewall |
| Hiện sai website | `apache2ctl -S`, Host, cổng, site được bật | Đổi tên/xóa hàng loạt virtual host |
| HTTP 403 | Error log, `namei -l`, worker, ACL, `Require`, DirectoryIndex | `chmod -R 777` |
| HTTP 404 | DocumentRoot, URL, chữ hoa/thường, vhost được chọn | Cho worker quyền ghi toàn cây |
| Reload thất bại nhưng web cũ còn hoạt động | Kết quả configtest, journal, bản cấu hình trên đĩa | Restart để ép nhận cấu hình lỗi |
| Không thấy log mới | Đúng vhost, đúng tệp, mức ghi, buffering/rotation, quyền và dung lượng | Xóa log hoặc đổi mọi owner thành worker |

Theo thứ tự: tái hiện một yêu cầu đã biết, ghi lại thời điểm/mã phản hồi, xem đúng log, kiểm tra một giả thuyết, sửa phạm vi nhỏ nhất và thử lại. Nếu quyền Unix có vẻ đúng nhưng vẫn bị chặn, tìm bằng chứng từ chính sách bổ sung trước khi thay đổi chúng.

## 9. Hoàn tác lab và tiêu chí hoàn thành

### 9.1. Ngừng website mà vẫn giữ bằng chứng

Nếu chỉ muốn bỏ kích hoạt website thực hành:

```bash
sudo a2dissite web-lab.conf
sudo a2disconf web-lab-listen
sudo apache2ctl configtest && sudo systemctl reload apache2
sudo apache2ctl -S
sudo ss -ltnp
```

Kiểm tra listener `127.0.0.1:8080` đã biến mất và các website có sẵn vẫn hoạt động. Các tệp nguồn, nội dung và log của lab được giữ nguyên để đối chiếu. Không dừng toàn bộ Apache và không xóa `/etc/apache2`, `/srv/www` hoặc `/var/log/apache2`.

Nếu đang khôi phục một chỉnh sửa cấu hình có sẵn ngoài lab, trả lại đúng bản đã sao lưu, kiểm tra cấu hình rồi reload và thử HTTP. Khôi phục tệp nhưng không xác nhận hành vi chưa phải hoàn tất rollback.

### 9.2. Danh sách tự đối chiếu

Bài thực hành hoàn thành khi bạn chứng minh được:

- [ ] Hiểu tệp cấu hình nguồn và liên kết kích hoạt khác nhau thế nào.
- [ ] Chỉ có listener mới trên loopback, không vô tình tạo listener công khai cho lab.
- [ ] Worker đọc được nội dung nhưng không ghi được vào thư mục website hoặc cấu hình.
- [ ] Yêu cầu trang có thật trả 200; URL không tồn tại trả 404.
- [ ] Thử đổi mode một tệp gây lỗi như dự kiến, sau đó đã khôi phục về 0640 và HTTP 200.
- [ ] Xác định được access log, error log và journal nào phục vụ mỗi câu hỏi.
- [ ] Rule rotation bao phủ đúng log; không chồng lấn và không mở rộng quyền ghi.
- [ ] Biết ngừng riêng lab mà không làm mất cấu hình hay bằng chứng của dịch vụ khác.

**Nguyên tắc cốt lõi:** cấu hình do quản trị viên kiểm soát, tiến trình web chỉ có quyền tối thiểu cần thiết, nhật ký được bảo vệ và có vòng đời rõ ràng. Mỗi thay đổi phải có cả phép kiểm tra cấu hình lẫn phép kiểm tra hành vi thực tế.
