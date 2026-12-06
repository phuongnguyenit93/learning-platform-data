# Chọn môi trường thực hành Linux, máy ảo hoặc container

Trong chương **Cài đặt** của module `NETWORK_PROXY_NGINX`, mục tiêu là tạo một môi trường có thể cài, cấu hình, chạy thử và chẩn đoán **Nginx** trước khi đi sâu vào virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng và logging. Một lab tốt phải cho phép quan sát được luồng request **client → Nginx → backend**, chỉnh sửa cấu hình và tạo lỗi có kiểm soát để học cách khắc phục.

Có ba cách thực hành phổ biến: **cài trực tiếp trên Linux**, **cài trong máy ảo Linux** và **chạy Nginx trong container**. Cả ba đều có thể đạt cùng mục tiêu kỹ thuật, nhưng khác nhau ở quyền quản trị, mô hình mạng, sự cô lập, cách lưu cấu hình và khả năng tái tạo môi trường.

Bài học giúp người học lựa chọn môi trường phù hợp và tự kiểm tra xem môi trường đó đã sẵn sàng để học Nginx hay chưa. Những lệnh mẫu bên dưới dùng Ubuntu/Debian, Nginx và Docker Compose; với bản phân phối hoặc runtime khác, cần điều chỉnh theo công cụ đang có.

## 1. Mục tiêu và điều kiện hoàn thành

Sau bài này, người học có thể:

1. Giải thích sự khác biệt giữa Linux cài trực tiếp, máy ảo (VM) và container ở mức kernel, mạng và hệ thống tệp.
2. Chọn môi trường dựa trên hệ điều hành máy cá nhân, tài nguyên máy, yêu cầu cô lập và bài thực hành dự kiến.
3. Xác định địa chỉ và cổng ở từng chặng: **máy client, máy host, VM/container và backend**.
4. Chạy Nginx, gửi request bằng `curl`, xem cấu hình thực thi và đọc log.
5. Chuẩn bị dữ liệu bền vững để chỉnh `nginx.conf`, chứng chỉ TLS và tệp log mà không đánh mất khi khởi động lại container.
6. Xử lý các lỗi ban đầu như trùng cổng, sai ánh xạ cổng, hostname không phân giải được và upstream không kết nối được.

**Điều kiện hoàn thành tối thiểu:** gửi được request từ máy học tới Nginx, nhận HTTP response, đọc được log của Nginx, xác định được nơi lưu file cấu hình và biết cách khởi động lại/reload sau khi thay đổi cấu hình.

## 2. Hiểu bốn lớp của một lab Nginx

Dù chạy theo phương án nào, trước tiên hãy tách bốn vai trò:

| Vai trò | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Client** | Tiến trình gửi HTTP request | Trình duyệt, `curl`, Postman |
| **Host** | Máy vật lý/hệ điều hành điều khiển môi trường lab | Laptop Linux, Windows hoặc macOS |
| **Nginx** | Tiến trình nhận request, phục vụ tĩnh hoặc proxy tới backend | `nginx` ở VM, host hoặc container |
| **Backend** | Ứng dụng/tiến trình được Nginx chuyển tiếp request | API chạy ở cổng `9000`, container `backend:80` |

Khi kiểm tra một hệ thống reverse proxy, phải biết ba thông tin ở mỗi chặng: **địa chỉ đích, cổng đích và giao thức** (HTTP, HTTPS, WebSocket, gRPC). “Truy cập được Nginx” chưa có nghĩa “Nginx truy cập được backend”.

Ví dụ định tuyến:

```mermaid
flowchart LR
    C["Client: trình duyệt / curl"] -->| "HTTP tới host:8080" | H["Host / cổng công bố"]
    H -->| "Chuyển tới Nginx:80" | N["Nginx"]
    N -->| "proxy_pass tới backend:80" | B["Backend"]
    N -. "access/error log" .-> L["Quan sát & chẩn đoán"]
```

Sơ đồ là ví dụ chung cho VM có port forwarding hoặc container có port publishing. Khi chạy trực tiếp trên Linux, chặng chuyển tiếp `host:8080 → Nginx:80` có thể không tồn tại; client kết nối thẳng tới cổng Nginx lắng nghe.

### Ba dạng cô lập

- **Linux cài trực tiếp (native)**: Nginx chạy như một tiến trình của hệ điều hành Linux đang sử dụng. Nó dùng kernel, địa chỉ IP, network namespace và filesystem của host, trừ khi người quản trị cấu hình cô lập riêng.
- **Máy ảo (VM)**: hypervisor tạo máy tính ảo chạy **kernel và hệ điều hành riêng**. VM có giao diện mạng, process, filesystem và dịch vụ riêng. Host truy cập VM qua NAT, port forwarding, bridged networking hoặc mạng ảo phù hợp.
- **Container**: tiến trình Nginx chạy với **kernel được chia sẻ từ host Linux/container VM** nhưng được cô lập bằng các cơ chế như namespaces và cgroups. Container có filesystem, cổng và DNS nội bộ của riêng nó. Docker Desktop trên Windows/macOS dùng một môi trường Linux trung gian để chạy Linux container; vì vậy không nên giả định container dùng kernel Windows/macOS trực tiếp.

VM thường cô lập hệ điều hành mạnh và trực quan hơn; container nhẹ, khởi động nhanh và dễ khai báo. Mức an toàn thực tế còn phụ thuộc cấu hình quyền, filesystem, mạng và chính sách của nền tảng.

## 3. Bảng quyết định nhanh

| Tiêu chí | Linux cài trực tiếp | Máy ảo Linux | Container |
| --- | --- | --- | --- |
| **Phù hợp nhất** | Học vận hành dịch vụ Linux, `systemd`, cấu hình Nginx thật trên host | Học như trên máy chủ riêng, thử thay đổi mạng và rollback | Thử nhiều cấu hình nhanh, tái lập lab, chạy proxy cùng nhiều backend |
| **Hệ điều hành host** | Linux | Windows, macOS hoặc Linux có hypervisor | Linux hoặc Windows/macOS có runtime phù hợp |
| **Kernel riêng cho lab** | Không | Có | Không; dùng kernel Linux của môi trường chạy container |
| **Thời gian dựng/xóa lab** | Tùy máy; cài gói thường nhanh | Chậm hơn vì cài cả hệ điều hành | Thường nhanh khi đã có image và runtime |
| **Tác động lên host** | Cao hơn: cổng, gói và dịch vụ hệ thống dùng chung | Thường cô lập tốt theo VM | Chủ yếu trong container, nhưng cổng publish/volume vẫn liên quan host |
| **Cấu hình bền vững** | File trên host, thường ở `/etc/nginx` | File trong ổ đĩa VM/snapshot | File trong bind mount/volume hoặc image; file chỉ trong lớp ghi của container dễ mất khi thay container |
| **Mạng cần hiểu** | Host IP, firewall, bind address | NAT, bridged, port forwarding, guest firewall | Port publishing, Docker network, DNS tên service |
| **Debug phổ biến** | `systemctl`, `journalctl`, `nginx -t` | Như Linux native, thêm tầng mạng VM | `docker compose logs`, `docker compose exec`, `docker inspect` |
| **Chi phí tài nguyên tương đối** | Không cần thêm OS | Cao hơn do thêm một OS | Thường nhẹ hơn VM Linux đầy đủ |
| **Điểm dễ vướng** | Trùng cổng 80/443, quyền ghi file | Không truy cập được guest, IP thay đổi | Nhầm `localhost`, port mapping, volume permission |

Không có phương án “tốt nhất” cho mọi bài. Nếu mục tiêu gần nhất là luyện cú pháp `server`, `location`, `proxy_pass` và kiểm tra response, **container thường có lợi thế tái lập nhanh**. Nếu muốn học cả `systemctl`, package manager và log của hệ thống Linux, **Linux trực tiếp hoặc VM** sát với cách quản trị máy chủ truyền thống hơn.

### Chọn theo tình huống thực tế

- **Đã dùng Linux trên laptop và có thể quản lý dịch vụ hệ thống:** chọn native Linux nếu không ngại sử dụng cổng và cấu hình của host. Nếu muốn giữ môi trường cá nhân sạch hơn, dùng container.
- **Đang dùng Windows/macOS, muốn học Nginx cùng lệnh Linux:** dùng VM Ubuntu/Debian hoặc Docker Desktop; trên Windows, WSL2 có thể cung cấp môi trường Linux thực hành. Tính năng `systemd` trong WSL phụ thuộc cấu hình phiên bản/distro.
- **Cần cùng một lab chạy trên nhiều máy:** ưu tiên Docker Compose kèm file cấu hình được lưu trong thư mục bài tập.
- **Muốn thử routing nhiều backend, reverse proxy, WebSocket, gRPC, cache:** container với nhiều service trên cùng network thường thuận tiện.
- **Muốn mô phỏng firewall, IP của máy chủ, network interface hoặc quy trình nâng cấp OS:** VM phù hợp hơn.
- **Muốn thực hành môi trường production gần với server Linux riêng:** VM hoặc Linux server giúp quan sát quy trình service manager; container vẫn phù hợp nếu production thực tế cũng dùng container.

## 4. Yêu cầu tối thiểu trước khi cài

Một lab Nginx không cần máy mạnh. Với cấu hình đơn giản, tham khảo:

| Thành phần | Gợi ý ban đầu |
| --- | --- |
| CPU | 1–2 vCPU cho VM nhỏ; container tùy host |
| RAM | Khoảng 1–2 GiB cho VM Linux tối giản; cần thêm nếu chạy desktop/backend |
| Dung lượng | Khoảng 8–16 GiB cho VM tối giản; container cần chỗ cho image và log |
| Mạng | Có thể tải gói/image; truy cập loopback và cổng lab từ client |
| Công cụ | Terminal, `curl`, trình soạn thảo text, quyền cài phần mềm |
| Quản lý phiên bản | Lưu file cấu hình trong thư mục riêng; biết phiên bản Nginx đang chạy |

Các con số chỉ là **mức tham khảo** cho bài học nhỏ, không phải cấu hình bắt buộc hay sizing production. Máy yếu có thể thực hành Nginx trên Linux server không có giao diện đồ họa; VM có desktop hoặc nhiều container backend sẽ cần nhiều tài nguyên hơn.

Chuẩn bị một bảng ghi lại:

```text
Host OS           : Windows / macOS / Linux
Môi trường Nginx  : Native / VM / Container
Địa chỉ client    : 127.0.0.1 hoặc IP máy khác
Cổng truy cập     : 8080 (HTTP lab), 8443 (HTTPS lab về sau)
Cổng Nginx trong môi trường: 80 hoặc 8080
Backend mẫu       : 127.0.0.1:9000 hoặc backend:80
Thư mục cấu hình  : /etc/nginx/... hoặc ./nginx/...
Nơi đọc log       : /var/log/nginx/... hoặc docker compose logs
```

Ghi rõ cổng **ở phía client** và cổng **Nginx lắng nghe**. Chúng có thể khác nhau khi dùng port mapping.

> **Phạm vi an toàn của lab:** ưu tiên bind cổng thực hành ở `127.0.0.1` trên host để chỉ truy cập từ máy học. Không đưa trang thử nghiệm, khóa API hoặc chứng chỉ tự ký lên Internet. Nếu cần thực hành truy cập từ máy khác, hãy mở cổng có chủ đích và cấu hình firewall.

## 5. Phương án A — Nginx chạy trực tiếp trên Linux

Cách này phù hợp khi bạn có Ubuntu/Debian (máy thật hoặc một môi trường Linux đã có sẵn), muốn hiểu cách Nginx được quản lý như một dịch vụ hệ thống.

### Bước A1. Nhận diện máy và kiểm tra cổng

Trên Linux:

```bash
cat /etc/os-release
uname -m
command -v curl
ss -ltn
```

- `/etc/os-release` cho biết bản phân phối, giúp chọn đúng package manager.
- `uname -m` cho biết kiến trúc CPU để tránh dùng nhầm gói/binary.
- `ss -ltn` liệt kê cổng TCP đang lắng nghe; xem có phần mềm khác sử dụng `:80` hoặc `:443` hay không.

Nếu thiếu `curl` hoặc `ss`, cài qua trình quản lý gói phù hợp; `ss` thường thuộc gói `iproute2` trên Debian/Ubuntu.

### Bước A2. Cài Nginx trên Debian/Ubuntu

```bash
sudo apt update
sudo apt install -y nginx curl
nginx -v
sudo nginx -t
```

Các lệnh trên dùng gói trong kho của bản phân phối. Tùy bản phân phối, phiên bản và module được biên dịch có thể khác phiên bản trên website Nginx. Nếu bạn muốn kiểm tra option build/module của binary đang chạy:

```bash
nginx -V 2>&1
```

Trên Fedora/RHEL và hệ tương thích dùng DNF, câu lệnh cài thường là `sudo dnf install nginx` (có thể cần bật repository thích hợp), sau đó quản lý dịch vụ tương tự khi `systemd` có sẵn. Không trộn đường dẫn repository/hướng dẫn của distro này sang distro khác.

### Bước A3. Khởi động và gửi request

Trên hệ thống Linux có `systemd`:

```bash
sudo systemctl enable --now nginx
sudo systemctl status nginx --no-pager
curl -I http://127.0.0.1/
```

Một cấu hình mới cài thường trả `HTTP/1.1 200 OK` cho trang mặc định, nhưng response phụ thuộc gói, cấu hình và trạng thái thực tế. Nếu nhận mã khác, xem `curl -i http://127.0.0.1/` và log trước khi kết luận cài lỗi.

Khi chỉnh cấu hình, kiểm tra cú pháp rồi reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`reload` yêu cầu Nginx nạp lại cấu hình và thường giữ các kết nối đang hoạt động trong quá trình chuyển worker; `restart` dừng/khởi động lại dịch vụ nên có thể gây gián đoạn nhiều hơn. Trong môi trường không chạy `systemd` (một số WSL/container), cần dùng cơ chế quản lý tiến trình của môi trường; đừng mặc định `systemctl` luôn hoạt động.

### Bước A4. Biết nơi tìm cấu hình và log

Một số vị trí thường gặp trên Debian/Ubuntu:

| Tài nguyên | Vị trí thường gặp |
| --- | --- |
| File cấu hình chính | `/etc/nginx/nginx.conf` |
| Thư mục cấu hình bổ sung | `/etc/nginx/conf.d/` |
| Virtual host theo cách đóng gói Debian/Ubuntu | `/etc/nginx/sites-available/` và `sites-enabled/` |
| Access/error log trên host | `/var/log/nginx/access.log`, `/var/log/nginx/error.log` |
| Nội dung web mặc định | Phụ thuộc distro/package, thường ở `/var/www/html` trên Ubuntu/Debian |

Không nên đoán một file được Nginx nạp chỉ vì file tồn tại. Dùng `sudo nginx -T` để xem **cấu hình hiệu lực sau các lệnh `include`**; output có thể chứa đường dẫn khóa và thông tin nhạy cảm, nên không chia sẻ nguyên văn ra nơi công khai.

```bash
sudo nginx -t
sudo journalctl -u nginx -n 50 --no-pager
sudo tail -n 50 /var/log/nginx/error.log
```

Một số gói/distro dùng vị trí log khác, hoặc log được cấu hình gửi tới syslog. Đọc cấu hình `access_log` và `error_log` để xác nhận vị trí.

### Điểm mạnh và giới hạn của native Linux

Native giúp bạn học rõ **quyền truy cập file, process, port, systemd, package upgrade và firewall**. Đổi lại, lỗi cấu hình hoặc cài thêm phần mềm có thể ảnh hưởng dịch vụ và cổng đang dùng trên máy cá nhân. Khi thử nhiều Nginx độc lập, cần quản lý binary, cấu hình, PID, port để tránh xung đột.

## 6. Phương án B — Nginx trên máy ảo Linux

Máy ảo cung cấp một Linux guest với mạng và filesystem riêng. Đây là lựa chọn phù hợp nếu máy chính là Windows/macOS, hoặc bạn muốn dễ dàng **snapshot/khôi phục** khi thử cấu hình sai.

### Bước B1. Tạo VM

Bạn có thể dùng một hypervisor được hệ điều hành hỗ trợ (ví dụ VirtualBox, VMware hoặc Hyper-V tùy nền tảng), tạo một VM Ubuntu Server/Debian Server và phân bổ tài nguyên tham khảo ở mục 4. Kiểm tra CPU virtualization được bật nếu hypervisor yêu cầu. Cài công cụ SSH nếu muốn quản trị từ terminal host.

Trong VM Linux, chạy lại **các bước A1–A4** để cài Nginx. Điểm khác biệt chính nằm ở **đường mạng từ host vào VM**.

### Bước B2. Chọn chế độ mạng VM

| Chế độ | Cách hoạt động | Khi nào dùng |
| --- | --- | --- |
| **NAT** | Guest thường ra Internet qua NAT của hypervisor; host không tự động có đường vào mọi cổng guest | Lab cô lập, ưu tiên an toàn |
| **NAT + port forwarding** | Ánh xạ cổng host sang địa chỉ/cổng guest | Muốn mở `localhost:8080` trên host để xem Nginx guest |
| **Bridged** | VM tham gia mạng LAN như thiết bị độc lập, nhận IP trên mạng phù hợp | Muốn thử gọi VM từ thiết bị khác trong LAN, khi chính sách mạng cho phép |
| **Host-only** | Mạng giữa host và VM (và các VM tương ứng); khả năng ra Internet phụ thuộc cách cấu hình | Muốn kiểm tra giao tiếp nội bộ mà hạn chế tiếp xúc LAN |

Ví dụ VM chạy Nginx ở guest `:80`, dùng NAT + port forwarding:

```text
Trình duyệt trên host
  http://127.0.0.1:8080/
             │
             ▼
Hypervisor: host TCP 8080 → guest TCP 80
             │
             ▼
VM Linux: Nginx listen 80
```

Bạn phải cấu hình port forwarding trong hypervisor; đây không phải tính năng tự phát sinh khi cài Nginx. Trên một số nền tảng cần chọn đúng interface/guest IP. Nếu thử từ máy khác trong LAN, ánh xạ bind ở loopback host sẽ không cho máy đó truy cập; cần chủ động thiết kế route, bind và firewall.

### Bước B3. Kiểm tra từ trong VM và từ host

Trong VM:

```bash
sudo nginx -t
curl -I http://127.0.0.1/
ip -br addr
ss -ltn
```

Trên host (sau khi thiết lập port forwarding TCP 8080 → guest 80):

```bash
curl -I http://127.0.0.1:8080/
```

Nếu **trong VM thành công nhưng host không truy cập được**, hãy kiểm tra port forwarding, địa chỉ guest, network adapter, firewall của guest/host và liệu cổng host đã bị chiếm. Đừng vội sửa `location` hay `proxy_pass` khi request còn chưa tới Nginx.

### Snapshot và quy trình làm bài

Tạo snapshot khi VM vừa cài Linux và Nginx hoạt động tốt. Sau mỗi loạt thí nghiệm (TLS, cache, load balancing), có thể tạo snapshot mới. Snapshot giúp quay lại trạng thái lab đã biết; nó không thay thế backup dữ liệu quan trọng và có thể chiếm thêm dung lượng.

## 7. Phương án C — Nginx trong Docker container

Container phù hợp để dựng Nginx và nhiều backend trên một laptop. Khi chạy Docker Compose, các service thường được kết nối qua network riêng và có thể tìm nhau bằng **tên service**. Đây là cách thuận tiện để thử `proxy_pass`, `upstream` và các tình huống backend lỗi.

**Tiền điều kiện:** Docker Engine cùng Docker Compose plugin đang hoạt động, hoặc Docker Desktop với Linux containers. Kiểm tra:

```bash
docker version
docker compose version
```

Nếu lệnh không hoạt động, cần cài hoặc khởi động Docker theo đúng hệ điều hành đang sử dụng trước khi làm tiếp. Trên Windows, mở terminal PowerShell hoặc terminal trong WSL tùy cách tích hợp Docker; về mặt mạng, Docker Desktop vẫn có một Linux engine phía sau.

### Bước C1. Dựng lab gồm Nginx proxy và một backend thật

Tạo thư mục học tập riêng **ngoài source code module** của người khác, ví dụ `nginx-lab/`:

```text
nginx-lab/
├── compose.yaml
├── proxy.conf
└── backend/
    └── index.html
```

Nội dung `backend/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Backend</title></head>
  <body><h1>Backend OK</h1><p>Response tu backend</p></body>
</html>
```

Nội dung `proxy.conf`, được mount vào `/etc/nginx/conf.d/default.conf` của proxy container:

```nginx
upstream demo_backend {
    server backend:80;
}

server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log  /dev/stderr warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://demo_backend;
    }
}
```

Nội dung `compose.yaml`:

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./proxy.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend

  backend:
    image: nginx:stable-alpine
    volumes:
      - ./backend/index.html:/usr/share/nginx/html/index.html:ro
```

Đây là lab tối giản có **hai tiến trình Nginx ở hai container khác nhau**: `proxy` nhận request từ client, còn `backend` chỉ phục vụ nội dung để mô phỏng một ứng dụng. Trong các bài sau, backend có thể được thay bằng ứng dụng Node.js, Java, Go, Python hoặc dịch vụ gRPC/WebSocket. Không cần public cổng của backend vì proxy dùng mạng nội bộ Compose để gọi `backend:80`.

`depends_on` ở đây chỉ yêu cầu tạo/khởi động backend trước proxy theo thứ tự; nó **không cam kết backend đã sẵn sàng trả request**. Trong ứng dụng thực tế cần health check và chiến lược chịu lỗi phù hợp.

### Bước C2. Khởi động và kiểm tra

Từ thư mục `nginx-lab/` chứa `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
```

Kết quả mong đợi: HTTP 200, phần body có `Backend OK`. Nếu trên Windows PowerShell, có thể dùng `curl.exe -i http://127.0.0.1:8080/` để chắc chắn gọi chương trình curl thay vì alias của shell.

Kiểm tra hai chặng riêng biệt:

```bash
# Từ chính container proxy, gọi backend qua DNS service Compose.
docker compose exec proxy wget -qO- http://backend:80/

# Từ host, gọi cổng đã được publish của proxy.
curl -i http://127.0.0.1:8080/
```

Image Alpine thường có `wget` qua BusyBox; nếu dùng image khác cần chọn công cụ có sẵn tương ứng. Hai phép thử trả lời hai câu hỏi khác nhau: “proxy container có thấy backend?” và “host/client có thấy proxy?”.

### Bước C3. Sửa cấu hình, kiểm tra và reload

Sau khi chỉnh `proxy.conf` trên host:

```bash
docker compose exec proxy nginx -t
docker compose exec proxy nginx -s reload
docker compose logs --tail=100 proxy
```

**Không dùng `systemctl reload nginx` bên trong container này**: container chính chạy tiến trình Nginx do Docker quản lý, không chạy một hệ thống init đầy đủ. Nếu `nginx -t` lỗi, sửa file và kiểm tra lại trước khi reload.

Để xem cấu hình đang được Nginx đọc:

```bash
docker compose exec proxy nginx -T
```

Để dừng và xóa các container/network do Compose tạo:

```bash
docker compose down
```

Các file bind mount (`proxy.conf`, `backend/index.html`) vẫn nằm trên host và có thể chạy lại bằng `docker compose up -d`. Tránh dùng các lệnh xóa volume/image hàng loạt khi chưa xác định dữ liệu cần giữ.

### Bước C4. Hiểu ba “localhost” khác nhau

Đây là lỗi phổ biến nhất khi học proxy trong container:

```text
HOST (máy học)
  127.0.0.1:8080  ──publish──▶  CONTAINER proxy:80
                                    |
                                    | http://backend:80
                                    ▼
                                CONTAINER backend:80
```

- **`127.0.0.1` trên host** trỏ về chính host.
- **`127.0.0.1` bên trong container proxy** trỏ về chính container proxy.
- **`backend` bên trong container proxy** là tên service Compose được DNS của mạng Compose phân giải đến backend; trên host, tên này thường không tự phân giải.

Vì thế, trong `proxy_pass` của container proxy, đừng dùng `http://127.0.0.1:80` để gọi container backend: địa chỉ đó quay lại proxy. Dùng `http://backend:80` như ví dụ. Nếu cần proxy tới backend đang chạy **trên host**, cơ chế truy cập host khác nhau giữa Linux Engine và Docker Desktop; không giả định tên `host.docker.internal` luôn có sẵn trên mọi bản cài đặt.

### Bước C5. Container lưu gì và mất gì?

Image là mẫu để tạo container; container có lớp filesystem ghi được. Khi thay container, các chỉnh sửa thực hiện **chỉ bên trong container** có thể mất. Dùng:

- **Bind mount** cho file `proxy.conf`, `nginx.conf`, chứng chỉ học tập và nội dung tĩnh muốn quản lý bằng Git. Trong ví dụ mount với `:ro` để container không tùy ý sửa file nguồn.
- **Named volume** hoặc bind mount có chủ đích cho dữ liệu cache/nghiệp vụ cần giữ. Cache có thể chủ động xóa khi thử nghiệm; cần phân biệt cache với dữ liệu quan trọng.
- **Container logs** qua `docker compose logs`; official Nginx image thường cấu hình access/error logs ra stdout/stderr, nhưng nếu đổi `access_log` hay `error_log` sang đường dẫn riêng thì phải kiểm tra nơi log được ghi.

Trên các host dùng SELinux, bind mount có thể cần chính sách nhãn bảo mật phù hợp (chẳng hạn tùy chọn mount `:z`/`:Z` nếu môi trường hỗ trợ). Không khắc phục lỗi quyền bằng cách mở `chmod 777` cho mọi file; hãy kiểm tra UID, quyền đọc file, SELinux context và đường dẫn mount.

## 8. Chọn mạng và cổng phù hợp với mục tiêu học

Port mapping chỉ dịch địa chỉ/cổng đến data plane; nó **không sửa directive `listen` của Nginx**. Trong Compose ở trên, `"127.0.0.1:8080:80"` nghĩa là Docker publish cổng TCP 8080 trên loopback host tới cổng TCP 80 trong container proxy.

| Môi trường | Client gọi | Nginx thực tế lắng nghe | Thành phần đưa request tới Nginx |
| --- | --- | --- | --- |
| Linux native, mặc định | `http://127.0.0.1:80/` | `listen 80` trên host | TCP stack host |
| VM NAT có port forward | `http://127.0.0.1:8080/` trên host | `listen 80` trong guest | Hypervisor NAT/port forwarding |
| VM bridged | `http://IP_VM:80/` | `listen 80` trong guest | Route/LAN và firewall |
| Docker Compose ví dụ | `http://127.0.0.1:8080/` | `listen 80` trong proxy container | Docker port publishing |

Muốn chạy HTTPS trong lab, có thể dành `8443` trên host/VM để ánh xạ tới `443` của Nginx, rồi cấu hình chứng chỉ và TLS trong Nginx. Nếu HTTP/2 hoặc gRPC cần được thử nghiệm, hãy xác định giao thức được dùng **ở cả hai chặng** client → Nginx và Nginx → backend. Chỉ mở port hoặc đặt tên file `.crt` không tự kích hoạt TLS/HTTP2.

### Làm việc với virtual host

Khi học `server_name`, bạn có thể dùng tên miền thử nghiệm như `api.nginx.lab.test` hoặc `static.nginx.lab.test`. Tên miền dưới `.test` dành cho thử nghiệm; không nên giả định DNS công cộng sẽ phân giải chúng.

Nếu muốn kiểm tra routing theo `Host` mà không sửa file hosts:

```bash
curl -i -H "Host: api.nginx.lab.test" http://127.0.0.1:8080/
```

Nếu cần kiểm tra cả HTTPS với SNI theo tên miền (sau khi bạn cấu hình TLS đúng), dùng:

```bash
curl --resolve api.nginx.lab.test:8443:127.0.0.1   https://api.nginx.lab.test:8443/
```

`--resolve` ép curl dùng IP cụ thể nhưng vẫn giữ hostname ở URL để gửi SNI/Host; chứng chỉ phải hợp lệ và được tin cậy với hostname ấy. Nếu dùng chứng chỉ tự ký, cấu hình CA tin cậy cho môi trường học hoặc dùng `--cacert` với chứng chỉ/CA tương ứng. Tùy chọn bỏ kiểm tra chứng chỉ `-k` chỉ nên dùng tạm để khoanh vùng lỗi, không dùng làm cách cấu hình bảo mật.

## 9. Môi trường nào thuận tiện nhất cho từng tính năng Nginx?

| Nội dung module | Native Linux | VM Linux | Container/Compose | Điều cần chuẩn bị |
| --- | --- | --- | --- | --- |
| Virtual host, `location`, URL rewrite | Rất phù hợp | Rất phù hợp | Rất phù hợp | Nhiều giá trị `Host` và route kiểm thử |
| `upstream`, cân bằng tải | Nhiều backend process/cổng | Nhiều VM/process nếu cần | Nhiều service dễ khai báo | Hai backend trả ID khác nhau |
| TLS/HTTPS | Cần cert, port, quyền file | Tương tự, cộng NAT/firewall | Mount cert, publish 8443:443 | Hostname, CA, SNI, nơi kết thúc TLS |
| Cache HTTP | Quan sát cache files trên disk | Quan sát trong guest | Mount volume nếu cần giữ cache | Cache key, TTL, kiểm thử HIT/MISS |
| WebSocket | Được hỗ trợ | Được hỗ trợ | Được hỗ trợ | Backend WebSocket, header Upgrade, idle timeout |
| gRPC | Được hỗ trợ nếu build đúng | Được hỗ trợ nếu build đúng | Được hỗ trợ nếu image/build đúng | HTTP/2, `grpc_pass`, TLS/ALPN khi dùng |
| Rate limiting | `limit_req` trên host | Như host | Như host; lưu ý IP/NAT | Cách nhận diện client, gửi nhiều request đo 429/503 theo cấu hình |
| Logging/chẩn đoán | `journalctl` + file log | Như host, thêm network guest | `docker compose logs` + container exec | Request ID, upstream status, thời gian |
| Kiểm soát truy cập | Cấu hình file/TLS/auth | Cấu hình và firewall VM | Cấu hình proxy + network policy Docker | Hiểu IP thật, danh tính client, vùng tin cậy |

**Ghi nhớ:** Nginx có thể cung cấp reverse proxy, load balancing, gRPC proxying, caching, access control và rate limiting tùy build/config. Container hay VM không tự cung cấp các chức năng đó; chúng chỉ tạo môi trường chạy. Với một số chức năng như active health checking hoặc gateway policy phức tạp, khả năng còn phụ thuộc phiên bản Nginx và sản phẩm/module đang dùng.

## 10. Quy trình chẩn đoán lỗi ban đầu

Một sai lầm thường gặp là chỉnh `proxy_pass` ngay khi không truy cập được trang. Hãy xác định request đã tới được tầng nào.

### Bước 1. Nginx có chạy và lắng nghe đúng cổng không?

Linux/VM:

```bash
sudo nginx -t
sudo systemctl status nginx --no-pager
ss -ltn
curl -v http://127.0.0.1/
```

Docker:

```bash
docker compose ps
docker compose logs --tail=100 proxy
docker compose exec proxy nginx -t
curl -v http://127.0.0.1:8080/
```

`systemctl` ở trên chỉ áp dụng môi trường có `systemd`. Nếu không thấy response, tìm lỗi theo thứ tự: process chưa chạy, Nginx không listen cổng đó, port đã bị chương trình khác chiếm, mapping/NAT sai hoặc firewall chặn.

### Bước 2. Proxy nhìn thấy backend chưa?

Ở lab Compose:

```bash
docker compose exec proxy wget -qO- http://backend:80/
```

Nếu truy cập backend trực tiếp từ proxy container thành công nhưng client nhận 502, đối chiếu `proxy_pass`, host/path, giao thức upstream, cổng và log. Nếu lệnh trên thất bại, hãy kiểm tra service backend, DNS nội bộ Compose và mạng giữa hai container.

### Bước 3. Phân biệt các lỗi thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm chứng |
| --- | --- | --- |
| `curl: (7) Failed to connect` / connection refused | Chưa có process listen tại IP:port, sai mapping | `ss -ltn`, `docker compose ps`, cấu hình NAT |
| Timeout kết nối | Firewall, route, bind address, VM NAT/bridged | Thử từ đúng nơi, kiểm tra guest/host firewall |
| HTTP `404` | Sai `location`, `Host`, route backend, rewrite | `curl -i -H 'Host: ...'` và access log |
| HTTP `403` | Quyền file, directory index hoặc policy truy cập | Error log và quyền đọc tệp |
| HTTP `502` | Không kết nối được upstream, sai port/protocol, backend đóng sớm | Error log; thử gọi backend từ proxy |
| HTTP `504` | Upstream phản hồi quá chậm/timeout | Thời gian request, `proxy_*_timeout`, log backend |
| Không thấy sửa đổi sau khi reload | Sửa nhầm file, volume chưa mount, config không được include | `nginx -T` và `docker compose config` |
| Không thể bind `:80` | Thiếu quyền, container không có capability cần thiết, cổng đang bị chiếm | Log khởi động, `ss`, ánh xạ sang 8080 nếu hợp lý |
| HTTPS báo lỗi certificate | Sai hostname/SNI, thiếu trust chain, chứng chỉ tự ký | Kiểm tra hostname, chuỗi chứng chỉ, nguồn CA |

Mã lỗi HTTP không luôn xác định chắc chắn tầng tạo ra lỗi. Hãy đối chiếu **client response, access/error log của Nginx và log backend** để biết lỗi xảy ra ở chặng nào.

### Bước 4. Phân biệt “không có log” và “log ở nơi khác”

Nếu log trống, có thể request chưa tới Nginx, access log bị tắt, log ghi ra stdout/stderr thay vì file, hoặc bạn đang xem nhầm Nginx instance. Kiểm tra lệnh:

```bash
# Linux/VM: dùng quyền đọc thích hợp.
sudo nginx -T

# Container: xem config, sau đó xem stdout/stderr của service.
docker compose exec proxy nginx -T
docker compose logs --tail=100 proxy
```

Tránh chia sẻ cấu hình đầy đủ khi nó chứa bí mật, chứng chỉ hoặc thông tin nội bộ. Log lab cũng nên loại bỏ token/cookie nếu bạn dùng dữ liệu thật để kiểm tra.

## 11. Ba bài thực hành nhỏ để xác nhận đã chọn đúng môi trường

**Bài 1 — Truy cập Nginx từ client.** Ghi địa chỉ/cổng client sử dụng, cổng Nginx thực sự listen và nơi diễn ra ánh xạ cổng. Kiểm chứng bằng `curl -i`, xác nhận response và access log. Nếu ở VM NAT, làm cả bài kiểm tra trong guest lẫn trên host; nếu ở Docker, làm từ container lẫn host.

**Bài 2 — Đổi virtual host hoặc nội dung backend.** Với lab Compose, sửa `backend/index.html` thành dòng “Backend version 2”, gọi lại `http://127.0.0.1:8080/` và xác nhận response thay đổi qua proxy. Sau đó chỉnh một chỉ thị hợp lệ trong `proxy.conf`, chạy `nginx -t` và reload. Điều này chứng minh bạn biết file nào bền vững và file nào được Nginx sử dụng.

**Bài 3 — Cố tình làm hỏng upstream rồi sửa.** Trong Compose, tạm dừng backend bằng `docker compose stop backend`; gọi proxy và quan sát lỗi kết nối upstream (thường nhận 502 hoặc lỗi liên quan tùy tình trạng kết nối), xem `docker compose logs proxy`. Sau đó khôi phục bằng `docker compose start backend` và thử lại. Đây là vòng chẩn đoán cơ bản trước khi học load balancing và health check.

### Tự kiểm tra nhanh

1. Vì sao `localhost:80` bên trong container Nginx thường không trỏ tới container backend?
2. Khi VM trả HTTP 200 từ trong guest nhưng host báo connection refused ở `localhost:8080`, nên kiểm tra những tầng nào?
3. Bind mount `:ro` khác gì với sửa file cấu hình trực tiếp trong container?
4. Vì sao `docker compose up -d` thành công chưa chứng minh backend đã sẵn sàng phục vụ?
5. Nếu muốn test gRPC/HTTP2 và TLS, chỉ ánh xạ `8443:443` đã đủ chưa?

**Gợi ý trả lời:** (1) loopback thuộc network namespace của container proxy; (2) port forward, đúng IP/port, firewall và việc host có process khác chiếm cổng; (3) file nguồn bền ở host và được mount chỉ đọc, còn sửa trong lớp ghi container dễ mất khi thay container; (4) thứ tự khởi động không đồng nghĩa readiness; (5) chưa, cần cấu hình Nginx/TLS/HTTP2 và upstream protocol phù hợp.

## 12. Checklist chuẩn bị cho các bài Nginx tiếp theo

- [ ] Đã chọn **native Linux, VM hoặc container** và biết vì sao phù hợp với mục tiêu.
- [ ] Nginx chạy được và `nginx -t` báo cú pháp hợp lệ.
- [ ] Client gửi request tới đúng IP:port và nhận HTTP response.
- [ ] Xác định được `listen`, port forwarding/publishing (nếu có), DNS/Host header.
- [ ] Có ít nhất một backend để thử `proxy_pass` và biết cách gọi trực tiếp backend từ nơi Nginx đang chạy.
- [ ] Đọc được access/error log và biết cách xem cấu hình hiệu lực.
- [ ] File cấu hình thử nghiệm nằm ở nơi có thể lưu giữ, sửa lại và khôi phục.
- [ ] Cổng lab ưu tiên bind loopback, không đưa dữ liệu/chứng chỉ thử nghiệm lên Internet.
- [ ] Biết các lệnh khởi động, reload, dừng và cách trả lab về trạng thái ban đầu.

Khi các mục này đạt, môi trường đã sẵn sàng để thực hành virtual host, `location`, upstream, TLS, WebSocket, gRPC, cache, giới hạn lưu lượng và kiểm soát truy cập theo các bài tiếp theo.

---

**Điểm mấu chốt:** Chọn môi trường theo **điều muốn quan sát**. Linux trực tiếp làm rõ Nginx như dịch vụ hệ thống; VM cho môi trường Linux riêng và thực hành mạng máy chủ; container cho một lab Nginx và backend dễ khai báo, chạy lại và chia sẻ. Dù chọn cách nào, hãy luôn xác định chính xác IP, cổng, giao thức, vị trí cấu hình và nơi đọc log ở từng chặng của request.
