# Nginx không khởi động: cú pháp lỗi, thiếu mô-đun, cổng bận và quyền truy cập

## 1. Nhận diện đúng kiểu lỗi trước khi sửa

Khi Nginx không khởi động, systemd có thể báo service failed, container có thể thoát ngay sau khi tạo, master process có thể không xuất hiện, hoặc Nginx đã chạy nhưng không listen trên port mong đợi. Các biểu hiện này có nguyên nhân khác nhau. Trước khi thay đổi hệ thống, hãy xác định process có khởi động được không, cấu hình có được nạp không, listener có bind được không và process có đủ quyền truy cập tài nguyên không.

Bốn nhóm lỗi trọng tâm:

1. **Cú pháp và context:** thiếu dấu chấm phẩy, ngoặc block, sai tên directive, đặt directive sai context hoặc include nhầm file.
2. **Module:** binary thiếu module, dynamic module chưa được nạp, file module sai đường dẫn hoặc không tương thích version/ABI.
3. **Port và địa chỉ:** process khác đang listen, Nginx instance khác còn chạy, bind sai IP hoặc listener IPv4/IPv6 xung đột.
4. **Quyền và tài nguyên:** không đọc được config/certificate/key, không mở được log/PID/temp/cache path, thiếu quyền bind cổng đặc quyền hoặc bị SELinux/AppArmor/systemd/container policy chặn.

Một service có thể vượt qua kiểm tra cú pháp nhưng vẫn không khởi động do port bị chiếm hoặc systemd chạy binary/config khác với lệnh kiểm tra thủ công.

```mermaid
flowchart TD
    A["Nginx không khởi động"]
    B["Thu thập exit status và error log"]
    C{"nginx -t thành công?"}
    D["Sửa syntax, include, context hoặc module"]
    E{"Có lỗi bind/listener?"}
    F["Xác định process giữ port và địa chỉ bind"]
    G{"Có lỗi permission/open/read/write?"}
    H["Kiểm tra user, path, ACL và security policy"]
    I["Kiểm tra binary, service unit và resource"]
    J["Khởi động theo đúng service manager"]
    K["Xác minh process, listener và request"]
    A --> B --> C
    C -->|Không| D --> C
    C -->|Có| E
    E -->|Có| F --> E
    E -->|Không| G
    G -->|Có| H --> G
    G -->|Không| I --> J --> K
```

Bài thuộc chương **Khắc phục sự cố** của module **NETWORK_PROXY_NGINX**. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Thu thập đúng log, exit status và cấu hình service thực sự sử dụng.
- Đọc và sửa lỗi cú pháp, include, directive và context.
- Phân biệt module chưa build, chưa load và không tương thích binary.
- Xác định process hoặc listener đang chiếm port/IP.
- Chẩn đoán quyền đọc certificate/key, mở log, PID, cache và temporary path.
- Phân biệt quyền Unix với SELinux/AppArmor và giới hạn từ systemd/container.
- Khôi phục dịch vụ có kiểm chứng và có phương án rollback.

## 2. Thu thập bằng chứng trước khi sửa

Không bắt đầu bằng việc xóa PID file, kill process hoặc đổi port tùy tiện. Ghi lại thời điểm lỗi, command đã chạy, exit code và thông báo đầu tiên có ý nghĩa trong error log.

### Xác định service và binary

Trên Linux dùng systemd:

```bash
sudo systemctl status nginx --no-pager -l
sudo systemctl cat nginx
sudo journalctl -u nginx -b --no-pager -n 100
command -v nginx
nginx -v
nginx -V
```

Các lệnh này cho biết service đang active/failed, cấu hình unit, ExecStart/ExecStartPre/ExecReload, PIDFile, override và binary trong PATH. Tên unit có thể khác tùy package hoặc môi trường.

nginx -v hiển thị version; nginx -V hiển thị configure arguments và build options, hữu ích để xác định module, prefix và đường dẫn mặc định. Nếu unit gọi binary bằng đường dẫn tuyệt đối, hãy dùng đúng binary đó để kiểm tra.

### Kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -T
```

- nginx -t kiểm tra cú pháp và thử mở các file được tham chiếu trong cấu hình.
- nginx -T thực hiện kiểm tra tương tự và in cấu hình cùng các file include đã nạp.
- Output nginx -T có thể chứa secret được ghi trực tiếp trong config; kiểm tra trước khi chia sẻ.

Nếu service dùng file config hoặc prefix riêng, truyền đúng tham số như trong ExecStart:

```bash
sudo /usr/sbin/nginx -t -c /etc/nginx/nginx.conf -p /etc/nginx/
```

Không kết luận service dùng cấu hình mặc định chỉ vì nginx -t không tham số đã thành công.

### Đọc error log

Vị trí phổ biến là /var/log/nginx/error.log, nhưng error_log có thể trỏ tới file khác hoặc stderr/syslog:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo journalctl -u nginx -b --no-pager -n 100
```

Đọc dòng lỗi đầu tiên liên quan tới lần khởi động hiện tại, sau đó xem các dòng lân cận. Nếu log file không có dòng mới, kiểm tra error_log path, journal và stderr của service. Lỗi mở chính error log có thể xuất hiện ở journal thay vì file dự kiến.

| Thông báo | Hướng điều tra |
| --- | --- |
| unexpected } / unexpected end of file | Ngoặc block hoặc cấu trúc file include |
| directive is not allowed here | Directive đặt sai context |
| unknown directive | Sai tên, thiếu module, version hoặc edition |
| dlopen() ... failed | Dynamic module không nạp được |
| bind() ... address already in use | Port/IP đang được process khác sử dụng |
| permission denied | Quyền file/path, ACL hoặc security policy |
| cannot load certificate | Certificate, key, format, path hoặc quyền |
| open() ... failed | File không tồn tại hoặc không thể truy cập |
| getpwnam() failed | User trong cấu hình không tồn tại |

## 3. Lỗi cú pháp, include và context

Nginx dùng cấu trúc block. Directive kết thúc bằng dấu chấm phẩy; block mở bằng dấu ngoặc nhọn và đóng bằng dấu ngoặc nhọn. Một ký tự thiếu có thể khiến các dòng phía sau bị phân tích sai.

### Thiếu dấu chấm phẩy hoặc ngoặc

Ví dụ lỗi:

```nginx
server {
    listen 80
    server_name app.example.test;

    location / {
        root /var/www/app;
}
```

Ví dụ trên thiếu dấu chấm phẩy sau listen 80 và thiếu dấu đóng server. Parser có thể báo vị trí phát hiện lỗi chứ không phải chính xác vị trí gây lỗi.

Cách xử lý:

1. Chạy nginx -t.
2. Đọc tên file và số dòng trong thông báo.
3. Kiểm tra vài dòng trước và sau vị trí đó.
4. Cân bằng block và kiểm tra dấu chấm phẩy.
5. Chạy lại nginx -t sau khi sửa.

Cấu hình đúng:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        root /var/www/app;
    }
}
```

### Directive đặt sai context

Các context chính gồm main, events, http, server, location và stream. Mỗi directive chỉ được phép ở một số context nhất định.

Ví dụ: worker_processes thuộc main context; worker_connections thuộc events; upstream và log_format thuộc http; proxy_pass thường nằm trong location.

Sai:

```nginx
http {
    server {
        location / {
            worker_processes auto;
        }
    }
}
```

Đúng:

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    server {
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Khi gặp directive is not allowed here, tra context của directive trong tài liệu đúng module. Không di chuyển directive theo phỏng đoán.

### Include sai hoặc trùng

Ví dụ:

```nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
```

Kiểm tra đường dẫn include, quyền đọc của master, glob có khớp file, file có bị include hai lần và block trong file con có đúng context không. Không khai báo cùng server block ở nginx.conf và conf.d nếu file chính đã include thư mục đó. Hai default_server trên cùng listener có thể khiến nginx -t thất bại.

Nếu nginx -t thành công nhưng service vẫn lỗi, so sánh binary trong PATH với ExecStart, file config với tham số -c, prefix -p, PID path, user/group và environment của service.

## 4. Thiếu module hoặc module không tương thích binary

Một directive có thể hợp lệ ở một bản Nginx nhưng báo unknown directive ở binary khác vì module không được build hoặc chưa được nạp.

### Phân biệt module

- **Module tĩnh:** được liên kết vào binary; không cần load_module.
- **Dynamic module:** là file .so riêng; cần nạp bằng load_module trước khi sử dụng directive.
- **Module không có trong package/binary:** cần cài package module tương thích hoặc build binary có module đó.

Dùng nginx -V để xem configure arguments. Các build option thường gặp gồm:

```text
--with-http_ssl_module
--with-http_v2_module
--with-http_stub_status_module
--with-stream
--with-stream_ssl_module
--add-module=...
--add-dynamic-module=...
```

Không giả định mọi package đều build cùng tập module. Tra tài liệu directive để xác định module và phiên bản yêu cầu.

### Nạp dynamic module

Ví dụ:

```nginx
load_module modules/ngx_http_image_filter_module.so;

worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

load_module phải ở main context, bên ngoài events/http/server, và khai báo trước khi cấu hình sử dụng directive của module. Đường dẫn tương đối được giải quyết theo prefix Nginx; dùng đường dẫn tuyệt đối nếu cần loại bỏ mơ hồ.

Kiểm tra:
- File .so có tồn tại không.
- Master có quyền đọc file và các thư mục cha không.
- Module có đúng kiến trúc CPU và ABI/build version không.
- Module có dependency shared library không.
- File cấu hình có thực sự được service nạp không.

### Lỗi binary module không tương thích

Thông báo module is not binary compatible thường cho biết module được build với version/configuration khác binary đang chạy. Không đổi tên file hoặc copy module từ một máy bất kỳ.

1. Ghi nhận nginx -v và nginx -V của binary đang dùng.
2. Xác định package/repository hoặc build pipeline cung cấp Nginx.
3. Cài module từ cùng package/version/build tương thích.
4. Nếu build từ source, dùng source version và configure arguments phù hợp.
5. Chạy nginx -t bằng đúng binary/config.
6. Chỉ start/reload sau khi kiểm tra thành công.

Unknown directive cũng có thể do sai chính tả, sai context, version cũ hoặc directive thuộc NGINX Plus. Ví dụ health_check active upstream thuộc NGINX Plus; không thể bật bằng cách thêm một module OSS bất kỳ.

## 5. Cổng đã được sử dụng hoặc địa chỉ bind không tồn tại

Lỗi bind thường xuất hiện trong error log:

```text
bind() to 0.0.0.0:80 failed (98: Address already in use)
still could not bind()
```

Mã lỗi và câu chữ phụ thuộc hệ điều hành. Nguyên nhân phổ biến:
- Apache, Caddy, HAProxy hoặc service khác đang listen port 80/443.
- Một Nginx master khác đã chạy.
- Hai service/container cùng publish một host port.
- Nginx bind IP không còn được gán trên máy.
- Listener IPv4/IPv6 hoặc wildcard chồng lấn.
- Một process cũ chưa dừng hoặc service bị khởi động hai lần.

### Xác định process giữ port

Trên Linux:

```bash
sudo ss -ltnp
sudo ss -ltnp 'sport = :80'
sudo ss -ltnp 'sport = :443'
```

Nếu có lsof:

```bash
sudo lsof -nP -iTCP:80 -sTCP:LISTEN
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

Đọc PID/process name rồi xác định service sở hữu process:

```bash
ps -fp <PID>
sudo systemctl status <service-name> --no-pager
```

Không kill process chỉ vì nó đang giữ port. Xác định đó có phải service hợp lệ và service nào được thiết kế để sở hữu cổng.

### Chọn cách khắc phục

- Nếu service khác không còn cần thiết, dừng nó theo service manager và xác nhận port đã được giải phóng.
- Nếu cả hai service cần chạy, phân chia port/IP hoặc đặt một reverse proxy/LB làm entry point.
- Nếu Nginx chạy trong container, kiểm tra host port mapping.
- Nếu Nginx listen trên IP cụ thể, xác minh IP đã được gán cho interface.
- Nếu có nhiều Nginx instance, mỗi instance cần config, prefix, PID và log path riêng.

Nhiều server block cùng khai báo listen 80 để phục vụ nhiều hostname là bình thường. Lỗi duplicate default server khác với bind conflict: nginx -t có thể phát hiện duplicate default server trước khi mở socket; bind address already in use thường xuất hiện lúc start/reconfigure thực sự mở listener.

### IPv4 và IPv6

Ví dụ:

```nginx
server {
    listen 0.0.0.0:80;
    server_name app.example.test;
}

server {
    listen [::]:80;
    server_name app.example.test;
}
```

Kiểm tra listener bằng ss -ltnp và địa chỉ interface bằng ip address. Hành vi socket IPv6 phụ thuộc ipv6only và hệ điều hành. Tránh thêm wildcard IPv4/IPv6 mù quáng khi đã có service chiếm một phía.

Nếu log ghi Cannot assign requested address, kiểm tra IP trong listen có tồn tại trên host và đã sẵn sàng tại thời điểm service start chưa. Với IP cấp động, cần phối hợp network-online và thứ tự khởi động service.

## 6. Lỗi quyền truy cập file, thư mục và certificate

Nginx cần quyền khác nhau ở từng giai đoạn. Master thường đọc cấu hình, mở listener, certificate, log và PID file; worker đọc static content và ghi temporary/cache khi cần. Xác định process nào đang truy cập file và thao tác đọc/ghi nào bị từ chối.

### Quyền Unix và thư mục cha

Lỗi thường gặp:

```text
open() "/var/log/nginx/error.log" failed (13: Permission denied)
cannot load certificate "/etc/nginx/tls/site.pem": BIO_new_file() failed
mkdir() "/var/cache/nginx/proxy_temp" failed (13: Permission denied)
```

Kiểm tra owner/group, mode, ACL, symlink và quyền execute/search trên mọi thư mục cha:

```bash
namei -l /etc/nginx/tls/site-fullchain.pem
namei -l /etc/nginx/tls/site-key.pem
ls -l /etc/nginx/tls/
id nginx
```

Tên user nginx chỉ là ví dụ; distro có thể dùng www-data hoặc user khác. Directive user đặt user/group cho worker process, không có nghĩa master nhất thiết chạy bằng user đó.

### Certificate và private key

Master cần đọc certificate và private key khi khởi động hoặc nạp cấu hình TLS. Private key phải được bảo vệ nhưng vẫn cần cho phép đúng master/service đọc.

Kiểm tra:
- ssl_certificate trỏ đúng PEM và có leaf/intermediate chain phù hợp.
- ssl_certificate_key trỏ đúng private key tương ứng.
- File tồn tại, format hợp lệ và không bị truncate.
- Quyền đọc của master và quyền traverse thư mục cha.
- Key có passphrase hay không và cơ chế nạp key của deployment.
- SELinux/AppArmor có cho phép đọc path không.

Không sửa bằng chmod -R 777. Không làm private key readable cho mọi user. Cấp quyền tối thiểu và giữ secret ngoài repository/log.

### Log, PID và temporary/cache path

Các directive liên quan:
- error_log/access_log: master mở file log theo cấu hình.
- pid: master cần tạo/cập nhật PID file và ghi được thư mục cha.
- client_body_temp_path, proxy_temp_path, fastcgi_temp_path: worker cần ghi file tạm khi buffering.
- proxy_cache_path: cần quyền tạo/ghi cache và thư mục liên quan.
- root/alias: worker cần đọc file và traverse thư mục static content.

Ví dụ tạo thư mục cache sau khi xác minh worker user/group và đường dẫn thực tế:

```bash
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy_temp
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy_cache
```

Không áp dụng owner/mode ví dụ một cách máy móc lên thư mục hệ thống.

Nếu log báo getpwnam("nginx") failed, user trong directive user không tồn tại hoặc NSS không phân giải được:

```bash
getent passwd nginx
getent group nginx
```

Thay nginx bằng user/group trong cấu hình. Dùng account chuẩn của package thay vì tự tạo user tùy tiện.

## 7. SELinux, AppArmor và chính sách hệ điều hành

Quyền Unix có thể cho phép truy cập nhưng SELinux/AppArmor vẫn từ chối. Khi log có Permission denied dù owner/mode đúng, kiểm tra policy enforcement.

### SELinux

```bash
getenforce
sudo ausearch -m AVC -ts recent
sudo journalctl -t setroubleshoot --since '-10 min' --no-pager
ls -Z /etc/nginx/tls/
ls -Zd /var/cache/nginx
```

Nếu AVC ghi nhận Nginx bị chặn đọc certificate, bind port hoặc ghi cache, kiểm tra file context/type theo policy của distro. Với path tùy chỉnh, có thể cần khai báo file context rồi dùng restorecon. Không tắt SELinux như cách sửa mặc định.

### AppArmor

```bash
sudo aa-status
sudo journalctl -k --since '-10 min' --no-pager
```

Tìm denial liên quan executable/profile Nginx và path bị chặn. Sửa profile theo quyền tối thiểu rồi reload profile theo quy trình distro. Không disable profile production chỉ để bỏ qua lỗi.

### systemd sandboxing

Unit có thể giới hạn filesystem/capability bằng ProtectSystem, ReadWritePaths, PrivateTmp, NoNewPrivileges hoặc CapabilityBoundingSet. Path có quyền Unix đúng vẫn có thể bị sandbox chặn.

```bash
sudo systemctl cat nginx
sudo systemctl show nginx -p User -p Group -p ProtectSystem -p ReadWritePaths -p CapabilityBoundingSet
```

Nếu cần ghi cache vào path read-only, chỉ thêm đúng path vào ReadWritePaths trong drop-in phù hợp. Sau khi đổi unit, dùng daemon-reload rồi restart theo quy trình; ưu tiên override thay vì sửa unit vendor.

## 8. Cổng đặc quyền và giới hạn tài nguyên

### Cổng dưới 1024

Trên Linux, bind port dưới 1024 thường cần quyền đặc biệt. Nginx package phổ biến chạy master với quyền root để mở port 80/443 rồi worker hạ quyền. Nếu chạy Nginx hoàn toàn bằng user không đặc quyền, log có thể báo permission denied khi bind.

Các lựa chọn:
- Chạy service theo unit/package chuẩn có master privilege phù hợp.
- Dùng port không đặc quyền như 8080 và để LB/container runtime publish cổng public.
- Cấp CAP_NET_BIND_SERVICE nếu kiến trúc cho phép và đã đánh giá cách package upgrade quản lý capability.

Không chạy worker bằng root chỉ để khắc phục bind. Master và worker có vai trò/quyền khác nhau.

### File descriptor và process limit

Khi máy hết file descriptor hoặc process limit, Nginx có thể không mở được log/socket/file hoặc không tạo worker. Dấu hiệu gồm Too many open files hoặc fork() failed.

```bash
ulimit -n
sudo systemctl show nginx -p LimitNOFILE -p TasksMax
sudo journalctl -u nginx -b --no-pager -n 100
```

Nếu cần tăng giới hạn, điều chỉnh unit override hoặc giới hạn hệ điều hành theo số connection/file descriptor thực tế. worker_connections không thể vượt giới hạn file descriptor của process một cách hữu ích; cần tính cả client, upstream, log và file mở.

### PID file cũ và nhiều master

Không xóa PID file chỉ vì nó tồn tại. Trước tiên kiểm tra PID có process thật không:

```bash
cat /run/nginx.pid
ps -fp "$(cat /run/nginx.pid)"
pgrep -a nginx
```

Nếu PID file trỏ tới master đang chạy, service có thể đã hoạt động và lệnh start lần nữa tạo xung đột. Nếu PID không tồn tại, xác nhận không có master khác dùng cùng prefix/config/PID path rồi mới dọn file stale theo quy trình.

Không chạy song song systemctl start nginx và lệnh nginx thủ công với cùng listener/PID file. Khi cần nhiều instance, mỗi instance phải có port, config, prefix, PID và log path riêng.

## 9. Khởi động Nginx trong systemd

Systemd có thể báo service start failed dù lỗi gốc nằm trong Nginx. Kiểm tra cả Nginx và unit:

```bash
sudo systemctl cat nginx
sudo systemctl status nginx --no-pager -l
sudo journalctl -xeu nginx --no-pager
sudo nginx -t
```

Đối chiếu:
- ExecStart gọi binary nào và có -c/-p không.
- ExecStartPre có chạy nginx -t với đúng config không.
- Type và PIDFile có phù hợp cách Nginx chạy không.
- Unit có drop-in override không.
- Service chạy bằng user/group nào.
- Path cần ghi có bị sandbox read-only không.

Sau khi xử lý nguyên nhân:

```bash
sudo nginx -t
sudo systemctl start nginx
sudo systemctl status nginx --no-pager -l
sudo journalctl -u nginx --since '-2 min' --no-pager
```

Nếu service đã active, dùng reload theo quy trình thay vì start thêm instance. Nếu start thất bại, không lặp liên tục; thu thập log mới và xử lý nguyên nhân.

Nếu cần sửa LimitNOFILE, ReadWritePaths hoặc capability, tạo drop-in bằng systemctl edit nginx. Sau khi thay unit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
sudo systemctl status nginx --no-pager -l
```

Restart có thể ảnh hưởng kết nối đang mở; production cần chọn reload hoặc rolling maintenance phù hợp.

## 10. Khởi động trong Docker và Kubernetes

### Docker

Nginx container thường thoát ngay khi cấu hình lỗi hoặc process chính kết thúc. Kiểm tra:

```bash
docker ps -a
docker logs --tail 100 nginx-container
docker inspect nginx-container
docker exec nginx-container nginx -t
```

docker exec chỉ dùng được khi container còn chạy. Nếu container đã thoát, có thể kiểm tra cùng image với mount config/secret tương ứng trong môi trường cô lập, nhưng không vô tình chạy service thật.

Nguyên nhân thường gặp:
- Bind mount ghi đè nginx.conf bằng file sai format hoặc rỗng.
- Mount certificate/key sai đường dẫn hoặc permission.
- Host port 80/443 đã được process/container khác publish.
- Container chạy non-root nhưng cố bind port đặc quyền.
- Root filesystem read-only nhưng Nginx cần ghi PID, log hoặc temp/cache.
- Entrypoint/command override không chạy Nginx như dự kiến.

Sửa source of truth như image, volume hoặc deployment manifest; không sửa tạm file bên trong container nếu nó sẽ bị ghi đè.

### Kubernetes

```bash
kubectl get pods -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl logs <pod-name> -n <namespace>
```

Kiểm tra Events, exit code, CrashLoopBackOff, mount ConfigMap/Secret, securityContext, container port và readiness/liveness probe. Nếu Pod chưa tạo được container, describe và Events hữu ích hơn logs.

Các nguyên nhân thường gặp:
- ConfigMap tạo file sai nội dung hoặc mount nhầm key/path.
- Secret không mount hoặc private key không đọc được bởi container user.
- runAsNonRoot nhưng image yêu cầu quyền bind port hoặc ghi path.
- readOnlyRootFilesystem true nhưng PID/temp/cache/log path chưa chuyển sang writable volume hoặc /tmp.
- Liveness/startup probe gọi sai path/port có thể khiến kubelet restart container; readiness probe thất bại thường chỉ đánh dấu Pod không Ready và loại khỏi endpoint nhận traffic, không tự restart container.
- securityContext/Pod Security policy chặn capability hoặc filesystem access.

Phân biệt container không khởi động vì Nginx process thoát với container đang chạy nhưng readiness probe thất bại.

## 11. Lab: chẩn đoán bốn lỗi khởi động thường gặp

Lab dùng Linux/staging có quyền quản trị. Tạo bản sao config riêng và không sửa file production. Cấu hình lab phải có PID và log path riêng để không đụng master hoặc log của Nginx production. Mỗi lần chỉ tạo một lỗi, ghi nhận thông báo, sửa nguyên nhân rồi chạy lại nginx -t.

Ví dụ khung cấu hình lab độc lập:

```nginx
pid /tmp/nginx-lab.pid;
error_log /tmp/nginx-lab-error.log;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-lab-access.log;

    server {
        listen 127.0.0.1:18080;
        server_name lab.example.test;
        location / {
            return 200 "lab ok\n";
        }
    }
}
```

### Bước 1 — lỗi cú pháp

Trong file lab, bỏ dấu chấm phẩy sau directive:

```nginx
server {
    listen 8080
    server_name lab.example.test;
    return 200 "ok\n";
}
```

Chạy:

```bash
sudo nginx -t -c /etc/nginx/nginx-lab.conf
```

Đọc file/dòng báo lỗi, thêm dấu chấm phẩy và kiểm tra lại.

### Bước 2 — directive của module không có

Dùng directive thuộc module không được build/nạp trong binary lab. Chạy nginx -t và ghi nhận unknown directive. Sau đó:
- Xem nginx -V.
- Xác nhận module cần thiết và edition/version.
- Nếu dynamic module, kiểm tra file .so và load_module.
- Chỉ cài/build module tương thích rồi test lại.

Không cố ý nạp .so không rõ nguồn gốc hoặc copy từ binary/version khác.

### Bước 3 — port đã bận

Khởi động một HTTP server lab trên port 18080, rồi cấu hình Nginx lab cũng listen port đó:

```bash
sudo ss -ltnp 'sport = :18080'
sudo nginx -t -c /etc/nginx/nginx-lab.conf
sudo nginx -c /etc/nginx/nginx-lab.conf
```

nginx -t có thể vẫn thành công vì port thường chỉ được bind lúc Nginx thực sự start. Khi start, đọc bind() ... address already in use. Dừng service lab đang chiếm port theo đúng cách hoặc đổi port Nginx lab, rồi thử lại.

### Bước 4 — quyền truy cập

Trong config lab, tham chiếu một certificate hoặc log path không tồn tại/không đọc được. Chạy nginx -t và đọc lỗi cannot load certificate hoặc open() failed. Sửa đúng path và quyền tối thiểu. Nếu Unix permission đúng nhưng vẫn bị từ chối, kiểm tra SELinux/AppArmor.

### Bước 5 — xác minh trạng thái cuối

```bash
sudo nginx -t -c /etc/nginx/nginx-lab.conf
sudo ss -ltnp
curl -i http://127.0.0.1:18080/
```

Xác nhận đúng process, port và response. Sau lab, dừng đúng instance lab bằng `sudo nginx -s quit -c /etc/nginx/nginx-lab.conf`, xác nhận PID lab đã thoát rồi hoàn nguyên file/port thử nghiệm. Không dừng Nginx production đang dùng port khác.

## 12. Bảng chẩn đoán nhanh

| Triệu chứng/log | Nguyên nhân thường gặp | Kiểm tra tiếp theo |
| --- | --- | --- |
| unexpected } | Ngoặc thừa hoặc block đóng sai | Kiểm tra cấu trúc từ vị trí báo lỗi về phía trên |
| unexpected end of file | Thiếu ngoặc hoặc file include chưa hoàn chỉnh | Kiểm tra block và file include |
| directive is not allowed here | Sai context | Tra context hợp lệ của directive |
| unknown directive | Sai tên, thiếu module, version/edition không hỗ trợ | nginx -V, load_module và tài liệu directive |
| dlopen() ... failed | Dynamic module thiếu, path sai hoặc dependency không có | Kiểm tra .so, thư mục cha, dependency và quyền |
| module is not binary compatible | Module build không khớp binary | Dùng package/build cùng version và configure arguments |
| bind() ... address already in use | Port/IP đã bị process khác bind | ss -ltnp, lsof và service sở hữu port |
| Cannot assign requested address | IP listen không tồn tại trên host | ip address và network startup order |
| permission denied khi bind 80/443 | Process thiếu quyền/capability | Master identity, service unit và capability |
| open() ... Permission denied | Unix permission, ACL, SELinux/AppArmor hoặc sandbox | namei -l, audit log, unit restrictions |
| cannot load certificate | Path, PEM format, key, chain hoặc quyền sai | openssl x509, namei -l và file key/cert |
| getpwnam() failed | User/group trong cấu hình không tồn tại | getent passwd và getent group |
| mkdir() ... failed | Temp/cache path không có hoặc không writable | Owner, mode, ACL và filesystem policy |
| Too many open files | File descriptor limit quá thấp hoặc cạn | ulimit -n và LimitNOFILE |
| fork() failed | Process/task limit hoặc thiếu tài nguyên | TasksMax, memory và process limit |
| Service active nhưng không listen | Sai port/address, config khác hoặc listener không được khai báo | nginx -T, ss -ltnp và curl |
| PID/process conflict | Master đã chạy hoặc instance chồng lấn | pgrep -a nginx, PID file và service manager |
| Container thoát ngay | Nginx test/start lỗi, mount config hoặc entrypoint sai | docker logs và inspect |
| Pod CrashLoopBackOff | Process thoát, config/secret/probe/securityContext lỗi | describe, logs và Events |

### Trình tự xử lý chuẩn

1. Ghi lại command, thời điểm, exit status và service/container identity.
2. Đọc journal/error log trước khi chỉnh sửa.
3. Xác nhận binary, config path và prefix mà service thực sự sử dụng.
4. Chạy nginx -t bằng đúng binary và tham số.
5. Sửa lỗi syntax/context/include trước.
6. Kiểm tra module/version/edition nếu có unknown directive hoặc dlopen.
7. Kiểm tra port/IP bind nếu cấu hình test thành công nhưng start thất bại.
8. Kiểm tra quyền file, thư mục, certificate, key, PID, log và temp/cache path.
9. Kiểm tra SELinux/AppArmor, systemd sandbox hoặc container security context.
10. Khởi động theo đúng service manager và xác minh process/listener/response.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** nginx -t dùng để làm gì?

*Gợi ý:* Kiểm tra cú pháp và thử mở file được tham chiếu. Nó không chứng minh Nginx sẽ bind được mọi port khi start.

**Bài 2.** Vì sao nginx -t thành công nhưng systemctl start nginx vẫn thất bại?

*Gợi ý:* Port bị chiếm, IP bind không tồn tại, service dùng binary/config khác, thiếu quyền hoặc systemd/container policy chặn.

**Bài 3.** unknown directive có luôn có nghĩa là thiếu module không?

*Gợi ý:* Không. Có thể sai chính tả, sai context, version cũ hoặc directive thuộc NGINX Plus.

**Bài 4.** Phân biệt module tĩnh và dynamic module.

*Gợi ý:* Module tĩnh được build vào binary; dynamic module là file riêng và cần load_module tương thích.

**Bài 5.** Vì sao không nên copy file .so từ một máy Nginx khác?

*Gợi ý:* Version, configure arguments, ABI, kiến trúc hoặc dependency có thể khác và làm module không tương thích.

**Bài 6.** Làm thế nào tìm process đang chiếm port 443?

*Gợi ý:* Dùng ss hoặc lsof, rồi xác định service sở hữu PID.

**Bài 7.** Hai server block cùng listen 80 có nhất thiết gây lỗi port bận không?

*Gợi ý:* Không. Đây là cách phục vụ nhiều virtual host bình thường; lỗi có thể là duplicate default server hoặc process ngoài đang giữ socket.

**Bài 8.** Vì sao chmod -R 777 /etc/nginx là cách sửa sai?

*Gợi ý:* Mở quyền quá rộng, có thể làm lộ private key và cho phép sửa cấu hình trái phép; cần cấp quyền tối thiểu.

**Bài 9.** Unix permission đúng nhưng Nginx vẫn bị Permission denied. Kiểm tra gì?

*Gợi ý:* SELinux AVC, AppArmor denial, systemd sandbox, container read-only filesystem và ACL.

**Bài 10.** Process nào cần đọc private key khi Nginx khởi động?

*Gợi ý:* Master process nạp cấu hình TLS và mở certificate/key; quyền cần được cấp cho đúng master/service context.

**Bài 11.** Vì sao không nên xóa PID file ngay khi service start thất bại?

*Gợi ý:* PID có thể trỏ tới master đang chạy; xóa file có thể làm service manager mất khả năng quản lý process và tạo instance chồng lấn.

**Bài 12.** Container CrashLoopBackOff nên kiểm tra gì trước?

*Gợi ý:* kubectl describe, Events, current/previous logs, ConfigMap/Secret mount, command/entrypoint và securityContext.

**Bài 13.** Nginx không thể ghi proxy cache dù process chạy. Cần kiểm tra đâu?

*Gợi ý:* proxy_cache_path, owner/mode của cache directory, worker user, ACL và policy filesystem.

**Bài 14.** Khi nginx -t thành công, bước xác minh tiếp theo là gì?

*Gợi ý:* Khởi động/reload đúng service manager, kiểm tra journal/process/listener và gửi request thực tế tới endpoint.

## 14. Checklist khôi phục dịch vụ và kết luận

- [ ] Ghi lại command, exit code, timestamp và thông báo lỗi đầu tiên.
- [ ] Xác nhận service name, binary, config path và prefix thực tế.
- [ ] Đọc systemctl status, journalctl hoặc log của container/Pod.
- [ ] Chạy nginx -t bằng đúng binary và tham số service sử dụng.
- [ ] Kiểm tra syntax, ngoặc, dấu chấm phẩy, include và directive context.
- [ ] Kiểm tra module tĩnh/động, version, edition, build flags và ABI.
- [ ] Dùng ss/lsof xác định process sở hữu port và địa chỉ listener.
- [ ] Phân biệt nhiều virtual host cùng port với duplicate default server hoặc bind conflict.
- [ ] Kiểm tra owner, group, mode, ACL và quyền traverse thư mục.
- [ ] Xác minh certificate, private key, log, PID, cache và temp path.
- [ ] Kiểm tra SELinux/AppArmor và systemd/container sandbox khi permission vẫn bị từ chối.
- [ ] Kiểm tra privileged port, capability, file descriptor và process limit.
- [ ] Không kill process, xóa PID file hoặc mở quyền rộng trước khi xác định nguyên nhân.
- [ ] Khởi động qua đúng service manager, xác minh master/worker và listener.
- [ ] Gửi request kiểm tra, đọc access/error log và giữ phương án rollback.

**Kết luận:** Nginx không khởi động thường do cấu hình không hợp lệ, module thiếu/không tương thích, socket không bind được hoặc process không có quyền truy cập tài nguyên cần thiết. nginx -t là bước đầu để loại trừ lỗi cấu hình, nhưng phải kết hợp đúng binary/config của service, journal/error log, kiểm tra listener và quyền ở runtime. Xử lý theo từng nguyên nhân, chỉ thay đổi tối thiểu cần thiết, sau đó xác minh master/worker, port và request thực tế trước khi xem dịch vụ đã phục hồi.

### Tài liệu tham khảo chính thức

- [NGINX — Command-line parameters](https://nginx.org/en/docs/switches.html): -t, -T, -c, -p và các tham số command line.
- [NGINX — Core functionality](https://nginx.org/en/docs/ngx_core_module.html): load_module, error_log, pid, user, process và worker settings.
- [NGINX — Building nginx from Sources](https://nginx.org/en/docs/configure.html): configure arguments và build module.
- [NGINX — Installing nginx](https://nginx.org/en/docs/install.html): cài đặt và quản lý binary.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, server block và process.
- [systemd — systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): status, cat, show, start, reload và daemon-reload.
- [systemd — systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): user, filesystem sandbox và process restrictions.
- [Docker — Troubleshoot containers](https://docs.docker.com/engine/containers/troubleshoot/): kiểm tra container logs và trạng thái.
- [Kubernetes — Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): describe, events và container logs.
