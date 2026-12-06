# Đọc `nginx -v` và `nginx -V` để xác định phiên bản, đường dẫn và mô-đun

Trong chương **Cài đặt** của module **NETWORK_PROXY_NGINX**, hai lệnh `nginx -v` và `nginx -V` là bước kiểm tra đầu tiên sau khi cài Nginx hoặc trước khi chẩn đoán một cấu hình không chạy. Chúng giúp trả lời ba câu hỏi: **đang gọi phiên bản Nginx nào, binary được biên dịch với các đường dẫn mặc định nào và những mô-đun/tùy chọn build nào có sẵn?**

Đây là kỹ năng nền tảng khi cấu hình Nginx làm web server hoặc reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời hữu ích khi triển khai cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và điều tra lỗi giữa proxy với backend.

**Kết quả học tập:** Sau bài này, bạn có thể chạy đúng hai lệnh, giải nghĩa đầu ra, tra cứu các đường dẫn mặc định, nhận biết mô-đun tĩnh/động và phân biệt **khả năng của binary** với **tính năng đã bật trong cấu hình đang chạy**.

## 1. Vì sao cần kiểm tra binary trước khi sửa cấu hình?

Cùng mang tên Nginx, các bản cài đặt có thể khác nhau về:

- **Phiên bản:** hệ điều hành, image container hoặc bản tự biên dịch có thể đóng gói những phiên bản khác nhau.
- **Đường dẫn:** một máy lưu cấu hình ở `/etc/nginx/nginx.conf`, máy khác có thể dùng `/usr/local/nginx/conf/nginx.conf`.
- **Mô-đun:** một số chức năng đã có sẵn trong binary, một số phải được bật lúc build hoặc nạp từ file mô-đun động.
- **Cách khởi động:** lệnh trong `PATH` có thể không phải binary mà service hoặc container đang sử dụng.

Ví dụ, một cấu hình `listen 443 ssl;` có thể báo không nhận diện tham số `ssl` nếu binary thiếu hỗ trợ SSL cho HTTP. Tương tự, cấu hình `stream { ... }` có thể không hoạt động nếu mô-đun stream chưa được tích hợp hoặc nạp. Trước khi thay đổi hàng loạt file, cần biết chính xác **binary nào** và **khả năng gì** đang được kiểm tra.

Điểm cốt lõi: **`nginx -V` mô tả bản Nginx được biên dịch ra sao; lệnh này không tự chứng minh cấu hình hiện hành đã dùng các tính năng đó.**

## 2. Chạy `nginx -v` và `nginx -V`

### 2.1. `nginx -v`: xem phiên bản ngắn gọn

Trên Linux hoặc Unix:

```bash
nginx -v
```

Ví dụ đầu ra minh họa:

```text
nginx version: nginx/1.x.y
```

`1.x.y` chỉ là ký hiệu minh họa, **không phải phiên bản hiện tại được xác minh**. Hãy dùng số mà máy của bạn thực sự in ra.

Lệnh này hữu ích để ghi nhanh phiên bản khi lập biên bản cài đặt, so sánh hai máy hoặc đối chiếu yêu cầu tối thiểu của một tính năng. Nó **không hiển thị** các đường dẫn biên dịch và danh sách tùy chọn build.

### 2.2. `nginx -V`: xem thông tin bản build đầy đủ

```bash
nginx -V
```

Chữ **`V` viết hoa** rất quan trọng. Đầu ra đầy đủ thường chứa:

1. Dòng phiên bản `nginx version: nginx/...`.
2. Thông tin trình biên dịch và thư viện TLS nếu bản build có hỗ trợ liên quan.
3. Các dòng mô tả TLS/SNI khi phù hợp với bản build.
4. Dòng `configure arguments: ...` liệt kê tùy chọn đã dùng để biên dịch.

Một ví dụ **giả lập, chỉ nhằm luyện cách đọc**, không đại diện cho gói cài đặt cụ thể:

```text
nginx version: nginx/1.x.y
built by gcc 12.x
built with OpenSSL 3.x
TLS SNI support enabled
configure arguments: --prefix=/usr/share/nginx --sbin-path=/usr/sbin/nginx --modules-path=/usr/lib/nginx/modules --conf-path=/etc/nginx/nginx.conf --error-log-path=/var/log/nginx/error.log --http-log-path=/var/log/nginx/access.log --pid-path=/run/nginx.pid --with-http_ssl_module --with-http_v2_module --with-http_realip_module --with-http_stub_status_module --with-stream=dynamic --with-compat
```

Không phải bản build nào cũng in đủ các dòng hoặc có cùng thứ tự, cùng compiler, đường dẫn hay thư viện TLS. Phần đáng đọc nhất để xác định đường dẫn và mô-đun là **`configure arguments`**.

### 2.3. Đầu ra có thể đi vào stderr

Nginx thường ghi thông tin của `-v` và `-V` ra **standard error (stderr)**. Vì vậy:

```bash
nginx -V > nginx-build.txt
```

có thể tạo file không chứa những dòng bạn muốn, dù lệnh đã chạy bình thường. Khi cần chuyển đầu ra sang công cụ lọc, dùng:

```bash
nginx -V 2>&1
nginx -V 2>&1 | grep -- '--with-http_ssl_module'
```

Ký hiệu `2>&1` gộp stderr vào stdout để có thể đưa toàn bộ thông tin qua pipeline. `grep` không thấy chuỗi cụ thể sẽ trả mã 1; điều đó chỉ có nghĩa chuỗi không xuất hiện trong kết quả đã tìm, chưa đủ để kết luận cả tính năng không tồn tại.

**Mẹo:** để nhìn từng tùy chọn `--...` nhanh hơn trên máy Linux có `tr` và `grep`:

```bash
nginx -V 2>&1 | tr ' ' '\n' | grep '^--'
```

Cách tách theo dấu cách này chỉ thích hợp để đọc nhanh: các tùy chọn như `--with-cc-opt='...'` có thể chứa khoảng trắng và bị chia thành nhiều mảnh. Khi cần dẫn chứng chính xác, lưu/đọc lại **toàn bộ dòng `configure arguments`**.

### 2.4. Bảng phân biệt các tham số thường gặp

| Lệnh | Thông tin cung cấp | Câu hỏi nó giúp trả lời |
|---|---|---|
| `nginx -v` | Phiên bản ngắn gọn | Binary được gọi có phiên bản nào? |
| `nginx -V` | Phiên bản, compiler/thư viện và tùy chọn build | Binary có đường dẫn mặc định và tùy chọn mô-đun gì? |
| `nginx -h` hoặc `nginx -?` | Trợ giúp tham số dòng lệnh | Cách dùng `-c`, `-p`, `-t`, `-T`…? |
| `nginx -t` | Kiểm tra cấu hình và khả năng mở các file được tham chiếu | Cấu hình đã chọn có hợp lệ không? |
| `nginx -T` | Kiểm tra và in cấu hình đang được nạp theo đường dẫn/chỉ định hiện tại | Nginx thực sự đọc những file cấu hình nào? |

`nginx -T` có thể in các cấu hình chứa giá trị nhạy cảm như token hoặc thông tin kết nối; chỉ chia sẻ bản đã được rà soát và che thông tin cần bảo vệ.

## 3. Tìm đúng binary đang được kiểm tra

Khi gõ `nginx`, shell tìm một chương trình trong `PATH`. Nếu trên máy có nhiều Nginx, phiên bản bạn kiểm tra có thể khác phiên bản chạy trong service.

Trên Linux:

```bash
command -v nginx
nginx -v
nginx -V 2>&1
```

Ví dụ `command -v nginx` trả `/usr/sbin/nginx`: đây là **đường dẫn lệnh mà shell tìm thấy**, chưa tự chứng minh systemd hoặc container đang chạy cùng binary.

Nếu có quyền xem service được hệ thống quản lý bằng systemd:

```bash
systemctl show -p ExecStart nginx
```

Đối chiếu đường dẫn binary trong `ExecStart` với đường dẫn tìm được từ `command -v nginx`. Với Linux có `/proc`, có thể xác định executable của một tiến trình Nginx đang chạy bằng cách đọc symlink `/proc/<pid>/exe` với đúng PID được chọn. Nếu hai binary khác nhau, chạy `-v` hoặc `-V` với **đường dẫn tuyệt đối của binary đang vận hành**.

Với container, hãy kiểm tra **bên trong container tương ứng**, chẳng hạn:

```bash
docker exec <ten_container> nginx -V
```

Đây là cú pháp mẫu; thay `<ten_container>` bằng tên container thật. Phiên bản trên host có thể không liên quan đến Nginx bên trong image.

Trên Windows (PowerShell), Nginx có thể không nằm trong `PATH`; khi chạy tại thư mục chứa file thực thi:

```powershell
.\nginx.exe -v
.\nginx.exe -V 2>&1
Get-Command nginx.exe
```

`Get-Command` kiểm tra lệnh được PowerShell phân giải. Khi cần xác nhận cấu hình từ một tiến trình hoặc dịch vụ khác, phải tiếp tục đối chiếu đường dẫn mà tiến trình/dịch vụ đó dùng.

## 4. Đọc đường dẫn mặc định trong `configure arguments`

Đầu ra `nginx -V` thường có các tham số đường dẫn. Chúng là **giá trị mặc định từ lúc biên dịch**, nên phải đọc cùng cách khởi chạy và cấu hình thực tế.

| Tùy chọn | Vai trò | Ví dụ minh họa |
|---|---|---|
| `--prefix` | Thư mục gốc dùng để phân giải một số đường dẫn tương đối của Nginx | `/usr/share/nginx` |
| `--sbin-path` | Đường dẫn binary Nginx theo cấu hình build/cài đặt | `/usr/sbin/nginx` |
| `--conf-path` | Đường dẫn file cấu hình chính mặc định | `/etc/nginx/nginx.conf` |
| `--modules-path` | Thư mục cài đặt các file mô-đun động khi build/cài đặt | `/usr/lib/nginx/modules` |
| `--error-log-path` | Đích error log mặc định, khi không có chỉ định khác | `/var/log/nginx/error.log` |
| `--http-log-path` | Đích access log HTTP mặc định | `/var/log/nginx/access.log` |
| `--pid-path` | Vị trí file PID mặc định | `/run/nginx.pid` |
| `--http-proxy-temp-path` | Vị trí file tạm do proxy HTTP dùng khi cần | Đường dẫn được ghi trong bản build |

Các đường dẫn trên **chỉ để minh họa**. Gói từ distro, image container và bản tự biên dịch có thể rất khác nhau.

### 4.1. `--prefix` khác `--conf-path`

Giả sử output có:

```text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
```

Lúc này file cấu hình chính mặc định là `/etc/nginx/nginx.conf`, **không phải** `/usr/share/nginx/conf/nginx.conf`. Không nên tự ghép `prefix + /conf/nginx.conf` khi đã có `--conf-path` tuyệt đối.

Khi Nginx dùng các đường dẫn tương đối, cách chúng được phân giải phụ thuộc directive và ngữ cảnh. Trong một số trường hợp chúng gắn với prefix, nhưng các đường dẫn tương đối của `include` và những cấu hình cụ thể cần kiểm tra theo quy tắc tương ứng; không nên suy đoán chỉ từ tên file.

### 4.2. Tham số khởi động có thể ghi đè mặc định

Nginx cho phép dùng các tham số như:

```bash
nginx -p /opt/my-nginx/ -c conf/nginx.conf -t
```

Ở đây `-p` chọn prefix khi chạy, `-c` chỉ định file cấu hình chính, và `-t` kiểm tra cấu hình thay vì khởi động. Do đó, **`--conf-path` trong `-V` chưa chắc là file đang được một service cụ thể nạp** nếu service sử dụng `-c`.

Nginx cũng hỗ trợ `-g` để đưa chỉ thị cấu hình toàn cục từ dòng lệnh; một service hoặc container entrypoint có thể dùng nó. Cấu hình trong file còn có thể ghi đè các vị trí log/PID mặc định bằng các directive tương ứng.

Để kiểm tra đúng thực tế:

1. Xác định binary mà service/container gọi.
2. Xem các tham số khởi động, đặc biệt `-p`, `-c` và `-g`.
3. Chạy kiểm tra cấu hình với đúng binary và bộ tham số cần thiết.
4. Đối chiếu các lệnh `include`, `load_module` và directive đường dẫn trong cấu hình mà Nginx nạp.

### 4.3. Phân biệt đường dẫn mô-đun và đường dẫn cấu hình

`--modules-path` cho biết vị trí cài đặt mô-đun động theo bản build, nhưng **không liệt kê các mô-đun đang có trong thư mục, cũng không cho biết chúng đã được nạp**. Một file `.so` được cài đặt trên đĩa vẫn cần được nạp theo cấu hình khi nó là mô-đun động.

Các ví dụ thường gặp:

```nginx
# Ví dụ minh họa trong ngữ cảnh cấu hình chính:
load_module /usr/lib/nginx/modules/ngx_stream_module.so;
```

Tên file, đường dẫn và cách đóng gói thực tế tùy bản Nginx. Directive `load_module` phải được đặt trong **ngữ cảnh main** (cấp ngoài các block như `events` và `http`). Nếu sử dụng đường dẫn tương đối cho `load_module`, phải tính cách Nginx phân giải đường dẫn từ prefix; không được mặc định lấy `--modules-path` làm thư mục tìm kiếm tự động cho mọi đường dẫn tương đối.

## 5. Xác định mô-đun và tính năng từ `nginx -V`

### 5.1. Đọc các cờ `--with-...`

Nginx có các mô-đun biên dịch sẵn theo mặc định và các mô-đun tùy chọn được chọn lúc build. Các cờ `--with-...` thường cho thấy một tính năng **tùy chọn đã được đưa vào bản build**.

| Cờ có thể gặp | Chức năng gắn với cờ | Liên hệ khi thực hành |
|---|---|---|
| `--with-http_ssl_module` | Hỗ trợ TLS/SSL cho HTTP | Cấu hình HTTPS, `listen 443 ssl` |
| `--with-http_v2_module` | Hỗ trợ HTTP/2 | Kết nối HTTP/2 tới client khi được cấu hình |
| `--with-http_v3_module` | Hỗ trợ HTTP/3/QUIC ở những bản build thích hợp | Triển khai HTTP/3 |
| `--with-http_realip_module` | Xử lý địa chỉ IP client gốc từ header/proxy tin cậy | Logging, giới hạn theo IP, truy cập phía sau proxy |
| `--with-http_stub_status_module` | Cung cấp số liệu trạng thái kết nối cơ bản | Theo dõi active/reading/writing/waiting |
| `--with-http_auth_request_module` | Xác thực/ủy quyền thông qua subrequest | Kiểm soát truy cập bằng dịch vụ xác thực |
| `--with-stream` hoặc `--with-stream=dynamic` | Hỗ trợ proxy TCP/UDP ở tầng stream | Proxy dịch vụ không phải HTTP |
| `--with-stream_ssl_module` | Hỗ trợ TLS trong ngữ cảnh stream, khi có stream | TLS cho proxy TCP |
| `--with-compat` | Hỗ trợ tương thích mô-đun động trong những điều kiện build phù hợp | Đóng gói/nạp một số mô-đun động |

Có cờ **`--with-http_ssl_module`** cho thấy hỗ trợ HTTP TLS ở bản build; nó **không chứng minh** đã có certificate, đã mở cổng 443 hoặc đã đặt `ssl` trong một `server`.

Có cờ **`--with-stream=dynamic`** cho thấy mô-đun stream được build dưới dạng **động**; chưa đủ để khẳng định file module đã được cài trên máy hoặc được nạp khi chạy.

Các tính năng có trong **module mặc định** không nhất thiết xuất hiện với cờ `--with-...`. Ví dụ, những bản build HTTP thông dụng có proxy HTTP, `location`, upstream HTTP, cơ chế cache, các directive giới hạn request và một số mô-đun khác mà không cần cờ `--with` riêng cho từng tính năng. Vì vậy, **không thấy `--with-http_proxy_module` không có nghĩa thiếu `proxy_pass`**.

Ngược lại, một cờ như `--without-http_proxy_module` biểu thị module HTTP proxy mặc định đã bị loại khỏi bản build. Phải đọc cả các cờ `--without-...` để tránh kết luận sai.

### 5.2. Mô-đun tĩnh, mô-đun động và mô-đun bên thứ ba

- **Mô-đun tĩnh (static module):** được liên kết trực tiếp vào Nginx executable khi build. Không có bước `load_module` riêng.
- **Mô-đun động (dynamic module):** được biên dịch thành shared object (thường là file `.so` trên Linux), cần tồn tại trên đĩa và được nạp qua `load_module`.
- **Mô-đun bên thứ ba:** có thể được build tĩnh hoặc động tùy cách xây dựng; các cờ `--add-module=...` và `--add-dynamic-module=...` có thể cho biết nguồn module được thêm lúc build.

Có thể gặp:

```text
--with-stream=dynamic
--with-compat
--add-dynamic-module=/build/custom_module
```

Chỉ nhìn `nginx -V`, bạn vẫn **chưa có danh sách đầy đủ các mô-đun động đã được cài đặt và nạp tại runtime**. Cần kiểm tra thư mục module, các `load_module` trong cấu hình và kết quả `nginx -t`.

Cũng cần hiểu rằng `--add-dynamic-module=/build/custom_module` phản ánh **đường dẫn mã nguồn lúc build**; nó không phải đường dẫn file `.so` phải có ở máy đang chạy.

### 5.3. Những tính năng không có một cờ riêng dễ tìm

| Nhu cầu | Cách xác định hợp lý |
|---|---|
| Reverse proxy HTTP, `proxy_pass` | Tìm cờ loại trừ `--without-http_proxy_module` và xác nhận bằng cấu hình/test với đúng binary |
| Cân bằng tải `upstream` HTTP | Kiểm tra `http`/`upstream` thực tế và cú pháp thuật toán áp dụng; không chỉ tìm `--with-upstream` |
| Cache HTTP | Kiểm tra các directive như `proxy_cache_path`, `proxy_cache` và cấu hình vùng cache |
| WebSocket proxy | Kiểm tra hỗ trợ proxy HTTP, header Upgrade/Connection và cấu hình timeout; không có cờ `--with-websocket_module` chuẩn cần tìm |
| gRPC proxy | Kiểm tra phiên bản tương thích và directive `grpc_pass`, thiết lập HTTP/2/TLS khi phù hợp; không suy từ một cờ `--with-grpc` chung |
| Giới hạn lưu lượng/truy cập | Đọc cấu hình `limit_req`, `limit_conn`, `allow`/`deny`, mô-đun liên quan và phạm vi áp dụng |
| Access log/error log | Xem `log_format`, `access_log`, `error_log` cùng các đường dẫn mặc định |
| HTTP/2, HTTP/3 | Xem cờ biên dịch và cấu hình protocol/listener; có module không đồng nghĩa client đang dùng protocol đó |

Không nên áp dụng danh sách cờ của **một bản phân phối cụ thể** cho mọi hệ điều hành. Khi cần chắc chắn một directive hoạt động, kết hợp phiên bản, mô-đun được build/nạp và **kiểm tra cấu hình với binary đích**.

## 6. Đọc thông tin compiler, OpenSSL và TLS

`nginx -V` còn có thể in các dòng như:

```text
built by gcc 12.x
built with OpenSSL 3.x
TLS SNI support enabled
```

Ý nghĩa:

- **`built by ...`:** compiler/toolchain dùng để tạo binary; có ích khi tìm lỗi tương thích hoặc bản build đặc biệt.
- **`built with OpenSSL ...`:** phiên bản thư viện được dùng khi biên dịch phần hỗ trợ TLS tương ứng.
- **`running with OpenSSL ...`:** nếu có, cho biết phiên bản OpenSSL được sử dụng tại lúc thực thi; có thể khác phiên bản lúc build trên một số hệ thống.
- **`TLS SNI support enabled`:** phản ánh hỗ trợ SNI; không khẳng định một virtual host HTTPS đã được thiết lập đúng.

Các tham số `--with-cc-opt=...` và `--with-ld-opt=...` cung cấp compiler/linker flags, chủ yếu phục vụ điều tra bản build, hardening hoặc thư viện liên kết. Các tham số như `--with-openssl=...` liên quan đến nguồn OpenSSL sử dụng trong quá trình build; **không coi đường dẫn đó là nơi chứa certificate của site**.

Khi chẩn đoán HTTPS, cần kiểm tra thêm certificate, private key, `listen ... ssl`, `server_name`, giao thức TLS, cổng đang lắng nghe và khả năng client kết nối. Chỉ đọc `nginx -V` chưa đủ để kết luận HTTPS đang hoạt động.

## 7. Quy trình xác minh thực tế từng bước

Giả sử bạn vừa cài Nginx để chuyển tiếp request tới hai backend ở cổng 9001 và 9002, đồng thời dự định bật HTTPS và logging.

### Bước 1: xác nhận lệnh và phiên bản

```bash
command -v nginx
nginx -v 2>&1
```

Ghi lại đường dẫn executable từ lệnh đầu và phiên bản từ lệnh thứ hai. Nếu bạn đang trong container hoặc server chạy nhiều Nginx, đối chiếu thêm đường dẫn executable đang chạy như mục 3.

### Bước 2: thu thập thông tin build

```bash
nginx -V 2>&1
```

Từ dòng `configure arguments`, ghi lại:

- `--prefix`, `--conf-path`, `--modules-path`;
- `--error-log-path`, `--http-log-path`, `--pid-path` nếu có;
- `--with-http_ssl_module` nếu chuẩn bị cấu hình HTTPS;
- các cờ HTTP/2, HTTP/3, stream hoặc các module khác cần cho bài thực hành.

Nếu output không có một tùy chọn đường dẫn cụ thể, hãy tìm giá trị mặc định theo tài liệu/bản build thay vì tự giả định đường dẫn của distro khác.

### Bước 3: xác nhận cấu hình được chọn

```bash
nginx -t
```

Ví dụ khi hợp lệ:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

Đây là **ví dụ minh họa**. Hai dòng thực tế phụ thuộc đường dẫn và bản cài đặt. `nginx -t` kiểm tra cú pháp và khả năng truy cập những file cần thiết, nhưng **không xác nhận backend 9001/9002 có thể phục vụ request** hoặc chứng minh một website HTTPS đã hoạt động từ đầu đến cuối.

Nếu service dùng `-c` hoặc `-p`, phải kiểm tra đúng bộ tham số mà service dùng. Sau đó mới đối chiếu cấu hình trong `server`, `location`, `proxy_pass` và `upstream`.

### Bước 4: kiểm tra mô-đun động khi có nhu cầu

Nếu `nginx -V` chứa:

```text
--with-stream=dynamic
```

thì còn phải xác nhận file mô-đun stream được cài đúng chỗ và đã được nạp. Minh họa trên một hệ thống có đường dẫn mô-đun như ví dụ:

```nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 8081;
        proxy_pass tcp_backend;
    }
}
```

Ví dụ này cho **stream TCP**, không phải một `location` HTTP. File `.so` và hỗ trợ stream phải thực sự tồn tại. Đặt `load_module` ở cấp main; các block `stream`, `http` và `events` cũng thuộc cấp main. Không cần bật stream chỉ để làm HTTP reverse proxy.

### Bước 5: lưu thông tin kiểm tra có thể tái hiện

Một bản ghi ngắn trong tài liệu vận hành nên bao gồm:

```text
Môi trường: máy/container nào
Binary đã kiểm tra: đường dẫn đầy đủ
Nginx version: kết quả từ -v
Build: phần configure arguments từ -V
Cấu hình khởi chạy: đường dẫn main config và tham số -p/-c/-g nếu có
Kiểm tra cú pháp: nginx -t thành công/thất bại
Tính năng cần dùng: TLS, HTTP/2, stream, logging...
```

Với cấu hình có các file `include`, chỉ biết `--conf-path` chưa đủ. Cần xác nhận **file cấu hình chính và các file được include** trước khi sửa.

## 8. Phân tích các tình huống lỗi thường gặp

### Tình huống A: có `--with-stream=dynamic` nhưng Nginx báo `unknown directive "stream"`

**Suy luận đúng:** module đã được build dưới dạng động nhưng có thể chưa được cài/nạp, hoặc lệnh đang kiểm tra một binary khác. Kiểm tra file `ngx_stream_module.so`, cấu hình `load_module` ở main context và chạy `nginx -t` bằng đúng executable.

Nếu thông báo là `"stream" directive is not allowed here`, đó lại thường là **sai ngữ cảnh**, chẳng hạn đặt `stream` bên trong `http`. Hai lỗi không nên xử lý bằng cùng một cách.

### Tình huống B: cần HTTPS nhưng output thiếu `--with-http_ssl_module`

**Suy luận:** bản build có thể thiếu mô-đun HTTP SSL tùy chọn. Kiểm tra đúng binary và đầu ra đầy đủ. Nếu bản build thật sự thiếu hỗ trợ, cần chọn gói/bản build có module tương ứng; chỉ thêm `listen 443 ssl` vào file cấu hình sẽ không tạo ra khả năng TLS.

Ngay cả khi có module SSL, lỗi certificate sai đường dẫn hoặc key không khớp vẫn cần xử lý trong cấu hình/triển khai.

### Tình huống C: `nginx -V` cho đường dẫn cấu hình khác file bạn đang chỉnh

**Ví dụ:** output build ghi `--conf-path=/etc/nginx/nginx.conf` nhưng service khởi động với `-c /opt/site/nginx.conf`. Khi đó file service đang dùng là file do `-c` chỉ định. Cần đối chiếu `ExecStart`, entrypoint của container hoặc cơ chế khởi động tương ứng.

Không nên kết luận Nginx bỏ qua thay đổi chỉ vì bản build in một đường dẫn khác; phải kiểm tra đường dẫn cấu hình đang được chọn lúc chạy.

### Tình huống D: `nginx -v` trên host khác phiên bản ghi trong log container

Có thể host và container chứa **hai binary riêng**. Kiểm tra lệnh ngay bên trong container và xác nhận image/tag cũng như executable. Cập nhật binary trên host không nhất thiết thay đổi Nginx trong container đang chạy.

### Tình huống E: `nginx -V` in phiên bản, nhưng `nginx -T` thất bại

`-V` chủ yếu đọc metadata của bản build; `-T` phải đọc và kiểm tra cấu hình. Vì vậy tình huống này hoàn toàn có thể xảy ra khi file cấu hình sai cú pháp, thiếu file include, thiếu certificate hoặc quyền truy cập không phù hợp. Xem thông báo lỗi cụ thể từ `-T`/`-t`.

### Tình huống F: grep không thấy `--with-http_proxy_module` nên nghĩ không có reverse proxy

Sai ở chỗ nhiều mô-đun HTTP của Nginx được **build theo mặc định**. Hãy tìm cả các cờ `--without-...`, xác định phiên bản phù hợp và thử cú pháp `proxy_pass` trong cấu hình hợp lệ. Không dùng sự vắng mặt của một cờ `--with-...` để chứng minh tính năng bị loại bỏ.

## 9. Bài thực hành: đọc đầu ra mẫu

Cho output giả lập:

```text
nginx version: nginx/1.x.y
built with OpenSSL 3.x
configure arguments: --prefix=/opt/nginx --sbin-path=/opt/nginx/sbin/nginx --conf-path=/opt/nginx/config/main.conf --modules-path=/opt/nginx/modules --error-log-path=/var/log/nginx/error.log --with-http_ssl_module --with-http_stub_status_module --with-stream=dynamic --without-http_rewrite_module
```

Hãy tự trả lời:

1. Đường dẫn cấu hình **mặc định** là gì? Có bắt buộc đó là file service đang dùng không?
2. Binary có khả năng hỗ trợ TLS/HTTPS cho HTTP không? Đã chắc cổng 443 đang mở chưa?
3. Từ `--with-stream=dynamic`, có thể khẳng định `stream { }` đang dùng được ngay không?
4. `--without-http_rewrite_module` cho biết điều gì?
5. Khi cần truy cập số kết nối cơ bản bằng `stub_status`, đã đủ điều kiện truy cập endpoint chưa?

**Đáp án có giải thích:**

1. Mặc định là `/opt/nginx/config/main.conf`. Service vẫn có thể ghi đè qua tham số `-c`.
2. Có hỗ trợ module HTTP SSL trong bản build. Chưa biết TLS được cấu hình, có certificate hay có listener cổng 443.
3. Chưa. Phải xác nhận file mô-đun động và `load_module`.
4. Module HTTP rewrite mặc định đã bị loại khỏi binary theo tùy chọn build đó. Các directive thuộc module ấy có thể không dùng được.
5. Chưa. Module `stub_status` được build nhưng cần cấu hình `location` có `stub_status;` và quyền truy cập phù hợp.

### Thử nhanh trên môi trường của bạn

Chạy lần lượt:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

Ghi lại phiên bản, ba đường dẫn `--prefix` / `--conf-path` / `--modules-path`, tình trạng hỗ trợ HTTP SSL và kết quả kiểm tra cấu hình. Nếu lệnh đầu tiên trả `command not found`, kiểm tra việc cài đặt và `PATH`; nếu đã biết đường dẫn tuyệt đối, hãy chạy executable từ đường dẫn đó.

## 10. Câu hỏi củng cố

**1. `nginx -v` và `nginx -V` khác nhau điều gì?**  
`-v` cung cấp phiên bản ngắn gọn; `-V` còn hiển thị thông tin build và các tham số cấu hình lúc biên dịch.

**2. Tại sao `--conf-path` không đủ để biết file mà service đang dùng?**  
Service có thể khởi động với `-c`, `-p` và `-g`, hoặc file chính có thể `include` nhiều file khác.

**3. Có `--with-http_ssl_module` có đồng nghĩa website đã phục vụ HTTPS không?**  
Không. Nó chỉ chứng minh khả năng HTTP SSL có trong binary; việc HTTPS thực sự hoạt động còn phụ thuộc cấu hình listener, certificate, mạng và client.

**4. Có `--with-stream=dynamic` có đồng nghĩa mô-đun stream đang được nạp không?**  
Không. Cần có shared object tương ứng và cấu hình `load_module` hợp lệ.

**5. Vì sao không thấy cờ `--with-...` chưa chắc là không có tính năng?**  
Nhiều module được build mặc định nên không cần cờ `--with` riêng. Cần xem cả `--without`, dạng build/nạp module và kiểm tra cấu hình thực tế.

---

**Điều cần nhớ khi vận hành:** bắt đầu bằng việc xác định **đúng binary**, dùng `nginx -v` để biết **phiên bản**, dùng `nginx -V` để biết **đường dẫn và tùy chọn build**, sau đó dùng thông tin khởi chạy cùng `nginx -t`/`nginx -T` để xác minh **cấu hình đang áp dụng**. Đó là chuỗi kiểm tra đáng tin cậy trước khi xử lý lỗi HTTPS, reverse proxy, stream, cache, logging hoặc tích hợp backend.
