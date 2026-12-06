# Phân biệt stop, quit, reload và restart trong quản lý tiến trình

Khi thay đổi cấu hình Nginx, người quản trị thường muốn thay đổi được áp dụng nhưng các kết nối đang xử lý vẫn tiếp tục hoạt động. Đó là lý do cần phân biệt bốn thao tác: **stop** để dừng nhanh, **quit** để dừng êm, **reload** để nạp lại cấu hình trong khi tiếp tục phục vụ, và **restart** để dừng rồi khởi động lại dịch vụ.

Hiểu sai các thao tác này có thể làm gián đoạn request đang xử lý, cắt kết nối WebSocket, khiến Nginx ngừng hoạt động sau một lần thay cấu hình lỗi hoặc gây nhầm lẫn khi hệ thống do systemd/Docker quản lý. Bài học thuộc phần **Cài đặt** của module **NETWORK_PROXY_NGINX**, áp dụng cho Nginx làm web server và reverse proxy phía trước ứng dụng, bao gồm các tình huống với virtual host, location, upstream, TLS/HTTPS, cache, kiểm soát truy cập, giới hạn lưu lượng và logging.

## 1. Nginx quản lý tiến trình như thế nào?

Nginx thường có **master process** và một hoặc nhiều **worker process**:

~~~mermaid
flowchart TD
    O["Người vận hành<br/>nginx -s / systemctl"] -->|"Tín hiệu quản lý"| M["Nginx master"]
    M --> W1["Worker 1"]
    M --> W2["Worker 2"]
    M --> WN["Worker N"]
    C["Trình duyệt / client"] -->|"HTTP(S)"| W1
    C -->|"HTTP(S)"| W2
    W1 -->|"proxy_pass"| A["Backend API"]
    W2 -->|"proxy_pass"| A
    WN -->|"proxy_pass"| A
~~~

- **Master** điều phối vòng đời worker, nạp cấu hình và nhận tín hiệu quản trị. Thông thường master không trực tiếp xử lý từng HTTP request.
- **Worker** nhận và xử lý các kết nối, phục vụ file tĩnh hoặc chuyển tiếp request tới backend; chúng có thể đang giữ nhiều kết nối HTTP keep-alive, WebSocket hoặc streaming.
- **Trình quản lý dịch vụ** (ví dụ systemd) là một tầng bên ngoài Nginx, quyết định cách khởi động, dừng và giám sát dịch vụ.

Lệnh **nginx -s ...** gửi tín hiệu tới master Nginx đang chạy. Lệnh **systemctl restart nginx** yêu cầu systemd thực hiện vòng đời dừng rồi khởi động dịch vụ; đây là cơ chế khác với việc gửi một tín hiệu quản lý Nginx.

Có thể quan sát tiến trình trên Linux bằng:

~~~bash
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
~~~

Kết quả thường có dòng **nginx: master process** và các dòng **nginx: worker process**. Trong container, việc tổ chức tiến trình có thể khác, chẳng hạn master là PID 1; cơ chế tín hiệu quản lý vẫn cần được hiểu theo tiến trình thực tế.

## 2. Bảng so sánh stop, quit, reload và restart

| Thao tác | Lệnh điển hình | Tác dụng chính | Có nạp cấu hình mới? | Kết nối đang hoạt động | Trạng thái sau cùng |
| --- | --- | --- | --- | --- | --- |
| **stop** | nginx -s stop | Dừng nhanh Nginx | Không | Có thể bị cắt giữa chừng | Không còn chạy |
| **quit** | nginx -s quit | Dừng êm; cho worker hoàn tất công việc đang phục vụ | Không | Được cố gắng hoàn tất trước khi worker thoát, tùy timeout | Không còn chạy |
| **reload** | nginx -s reload | Nạp cấu hình mới và chuyển giao giữa worker cũ/mới | Có, nếu áp dụng thành công | Worker cũ tiếp tục phục vụ kết nối hiện có; worker mới nhận lưu lượng mới | Tiếp tục chạy |
| **restart** | systemctl restart nginx | Dừng và khởi động lại dịch vụ do manager điều khiển | Có, nếu lần khởi động mới thành công | Có thể gián đoạn; tùy cách service unit dừng tiến trình | Chạy với master mới hoặc thất bại khi khởi động |

Ba lệnh đầu là các thao tác có sẵn của Nginx và tương ứng với tín hiệu hệ điều hành:

| Lệnh | Tín hiệu master nhận | Ý nghĩa |
| --- | --- | --- |
| nginx -s stop | **TERM** | Fast shutdown |
| nginx -s quit | **QUIT** | Graceful shutdown |
| nginx -s reload | **HUP** | Nạp lại cấu hình, khởi chạy worker mới và dừng êm worker cũ |
| nginx -s reopen | **USR1** | Mở lại file log, thường dùng khi xoay vòng log |

**Nginx không có lệnh nginx -s restart.** Restart là thao tác của systemd, Docker hoặc trình quản lý khác; nếu chạy Nginx thủ công, muốn khởi động phải gọi chương trình **nginx**, còn **-s** dùng để gửi tín hiệu cho phiên đang chạy.

## 3. stop — dừng nhanh

Lệnh điều khiển trực tiếp:

~~~bash
sudo nginx -s stop
~~~

Master nhận tín hiệu **TERM** và thực hiện dừng nhanh. Kết nối hiện hữu không được bảo đảm có đủ thời gian để hoàn tất. Một client tải file lớn có thể mất kết nối, một API request đang chờ backend có thể không kịp trả response và một phiên WebSocket có thể bị đóng.

~~~text
Client --- yêu cầu đang xử lý ---> Nginx worker --- gọi API ---> Backend
                                      |
                               nginx -s stop
                                      |
                             Dừng tiến trình nhanh
                                      |
                        Client có thể mất response
~~~

Stop thích hợp khi mục tiêu thật sự là tắt nhanh, chẳng hạn tình huống khẩn cấp cần chấm dứt lưu lượng. Nó **không phải thao tác mặc định** sau khi sửa server_name, location, upstream hoặc chứng chỉ TLS, vì những thay đổi cấu hình bình thường có thể được áp dụng bằng reload.

Tên lệnh **systemctl stop nginx** có cùng mục tiêu cuối là dừng dịch vụ, nhưng **không nhất thiết dùng đúng TERM và không nhất thiết có cùng cách dừng nhanh**. Một service unit có thể định nghĩa ExecStop, KillSignal hoặc timeout riêng. Cần xem unit đang dùng nếu muốn biết cách nó xử lý kết nối.

## 4. quit — dừng êm (graceful shutdown)

Lệnh:

~~~bash
sudo nginx -s quit
~~~

Master nhận tín hiệu **QUIT** và bắt đầu dừng êm. Worker dừng nhận công việc mới theo quy trình shutdown, cố gắng hoàn tất các kết nối/request đang xử lý rồi mới thoát. Với HTTP request ngắn, quá trình này thường diễn ra nhanh hơn so với một phiên tải file lớn hoặc kết nối streaming kéo dài.

Ví dụ, khi bảo trì máy chủ, quit có thể cho phép response của những khách hàng đang truy cập hoàn thành trước khi tiến trình kết thúc. Tuy nhiên, **quit vẫn khiến Nginx ngừng phục vụ sau khi dừng xong**. Nếu muốn áp dụng cấu hình mới nhưng vẫn nhận lưu lượng, cần dùng reload.

“Dừng êm” không đồng nghĩa bảo đảm tất cả kết nối sẽ sống mãi:

- WebSocket, gRPC streaming, Server-Sent Events hoặc long polling có thể tồn tại rất lâu.
- Bộ quản lý dịch vụ/container có thể có thời hạn dừng rồi buộc tiến trình kết thúc.
- Nginx có chỉ thị **worker_shutdown_timeout** để đặt thời hạn dừng êm của worker.

Ví dụ chỉ thị nằm trong ngữ cảnh **main**, ở cấp cao nhất của cấu hình:

~~~nginx
# Ngữ cảnh main, không nằm trong http/server/location.
worker_shutdown_timeout 30s;
~~~

Nếu hết thời hạn, Nginx cố đóng các kết nối còn mở để kết thúc worker. Giá trị **30s** ở đây chỉ mang tính minh họa; việc chọn thời hạn phải xét thời gian xử lý request, khả năng reconnect của client và đặc điểm giao thức.

Nếu dùng Nginx cùng systemd với chính sách tự khởi động lại, việc tự gửi **nginx -s quit** có thể tương tác với chính sách của trình quản lý. Khi muốn service ở trạng thái stopped, nên điều khiển từ công cụ đang sở hữu vòng đời dịch vụ.

## 5. reload — thay đổi cấu hình trong khi tiếp tục phục vụ

Đây là thao tác thường dùng nhất sau khi chỉnh file Nginx:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

**nginx -t** kiểm tra cú pháp và các tài nguyên mà cấu hình tham chiếu trong phạm vi kiểm tra của Nginx. Nó không tự áp dụng thay đổi vào tiến trình đang chạy. **nginx -s reload** gửi tín hiệu **HUP** tới master để yêu cầu nạp và áp dụng cấu hình mới.

Khi nhận HUP, master thực hiện chu trình:

1. Đọc lại cấu hình.
2. Kiểm tra tính hợp lệ và thử mở các tài nguyên cần thiết như file log hoặc socket lắng nghe.
3. Nếu cấu hình áp dụng được, khởi chạy các worker mới sử dụng cấu hình mới.
4. Yêu cầu worker cũ ngừng nhận kết nối mới và hoàn tất công việc đang xử lý rồi thoát.
5. Tiếp tục điều phối dịch vụ bằng master hiện có và nhóm worker mới.

~~~mermaid
sequenceDiagram
    participant O as Người vận hành
    participant M as Master
    participant Wc as Worker cũ
    participant Wm as Worker mới
    O->>M: HUP (nginx -s reload)
    M->>M: Đọc, kiểm tra và thử áp dụng config
    alt Áp dụng thành công
        M->>Wm: Khởi chạy với config mới
        Wm-->>Wm: Nhận kết nối mới
        M->>Wc: Yêu cầu dừng êm
        Wc-->>Wc: Hoàn tất kết nối đang phục vụ
        Wc-->>M: Thoát
    else Không áp dụng được
        M-->>M: Giữ cấu hình cũ đang hoạt động
        M-->>O: Ghi lỗi để kiểm tra
    end
~~~

Nhờ cơ chế này, reload **thường giảm tối đa gián đoạn** đối với request HTTP thông thường. Trong một khoảng ngắn, máy có thể có cả worker cũ và worker mới. Với kết nối kéo dài như WebSocket hay gRPC streaming, worker cũ có thể còn tồn tại sau reload; nếu có thời hạn worker_shutdown_timeout thì các kết nối đó có thể bị đóng khi hết hạn.

### Nếu cấu hình mới có lỗi thì sao?

Khi Nginx master không áp dụng được config mới, nó thông thường **giữ cấu hình và worker cũ**, tiếp tục phục vụ. Đó là ưu thế quan trọng so với restart vốn có thể dừng service trước khi lần khởi động mới thất bại.

Ví dụ:

~~~text
Trước reload: config A hợp lệ, site đang chạy
Sửa file:     config B có lỗi cấu hình
nginx -t:     FAILED
Không reload và không restart; sửa B, thử lại
~~~

Ngay cả nếu lệnh reload đã được gọi, dòng thông báo **signal process started** chỉ cho biết tín hiệu đã được gửi; **không bảo đảm master đã áp dụng cấu hình mới**. Cần xem error log và kiểm thử request thực tế sau reload.

### Những thay đổi thường dùng reload

| Thay đổi | Điều cần kiểm tra sau reload |
| --- | --- |
| Thêm virtual host, đổi server_name hoặc location | Truy cập đúng Host, cổng và đường dẫn |
| Đổi proxy_pass, upstream hoặc thuật toán cân bằng tải | Backend thực nhận URI nào, có 502/504 không |
| Gia hạn chứng chỉ hoặc đổi cấu hình TLS/HTTPS | Chứng chỉ đúng tên miền, chuỗi tin cậy và handshake |
| Thay timeout, giới hạn tốc độ hoặc quyền truy cập | Lưu lượng bình thường và các request bị giới hạn hoạt động đúng |
| Bật/tinh chỉnh proxy cache và nén | Header, cache hit/miss, tính riêng tư dữ liệu |
| Thay logging và metric | Log đúng file, đúng trường, request ID liên kết được |
| Sửa cấu hình WebSocket hoặc gRPC proxy | Handshake/streaming và khả năng duy trì kết nối |

Reload Nginx **không tự triển khai backend mới** và không khởi động lại ứng dụng, DB hay Redis. Nếu API trả HTTP 500 do lỗi nghiệp vụ, reload proxy không tự sửa được nguyên nhân.

## 6. restart — dừng rồi khởi động lại dịch vụ

Trên Linux dùng systemd:

~~~bash
sudo systemctl restart nginx
~~~

systemd điều khiển quá trình **dừng service** theo cấu hình unit, sau đó **khởi động lại**. Nếu thành công, Nginx có master và worker thuộc phiên chạy mới. Khác reload, restart có một giai đoạn chuyển tiếp dừng–khởi động, có thể khiến client gặp gián đoạn hoặc phải kết nối lại.

Ảnh hưởng thực tế phụ thuộc service unit, cách dừng tiến trình, thời gian khởi động và kiến trúc: có unit dừng êm; có môi trường có load balancer và nhiều replica. Vì vậy không thể kết luận mọi restart đều cắt mọi kết nối ngay lập tức, nhưng **không nên mặc định restart là một thao tác không gián đoạn**.

Một rủi ro đặc biệt là lần khởi động lại thất bại:

~~~text
Nginx đang chạy với cấu hình A
    |
    +-- Sửa file thành cấu hình B chưa kiểm tra
    |
    +-- systemctl restart nginx
             |
             +-- Service cũ dừng
             |
             +-- Khởi động với B thất bại
             |
             +-- Site có thể không phục vụ được
~~~

Vì vậy, **luôn kiểm tra nginx -t trước khi restart** và chỉ chọn restart khi cần khởi tạo lại vòng đời dịch vụ, chẳng hạn một số thay đổi binary, tham số khởi chạy, môi trường hoặc quy trình vận hành đã được xác định. Một số quy trình nâng cấp binary Nginx có cơ chế chuyển giao riêng, nên không phải mọi nâng cấp đều bắt buộc full restart.

Khi service đang không chạy, cần **systemctl start nginx** để khởi động. **nginx -s reload** không phù hợp vì không có master nào đang chạy để nhận HUP.

## 7. Các công cụ điều khiển khác nhau

### 7.1. Trên Linux với systemd

~~~bash
# Đọc cấu hình, không tác động tới các kết nối đang phục vụ.
sudo nginx -t

# Nạp lại cấu hình khi service hỗ trợ reload.
sudo systemctl reload nginx

# Điều khiển vòng đời của toàn bộ service.
sudo systemctl stop nginx
sudo systemctl start nginx
sudo systemctl restart nginx

# Kiểm tra trạng thái và log.
systemctl is-active nginx
sudo systemctl status nginx
sudo journalctl -u nginx -n 80 --no-pager
~~~

**systemctl reload nginx** chỉ hoạt động khi service unit hỗ trợ thao tác reload. Nhiều bản cài đặt dùng ExecReload gọi lệnh gửi HUP cho Nginx, nhưng hành vi cụ thể là do unit quy định. Có thể xem:

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecReload -p ExecStop -p KillSignal
~~~

Khi systemd quản lý service, thường nên dùng systemctl để đưa dịch vụ tới trạng thái cuối mong muốn. Tránh lẫn lộn lệnh trực tiếp gửi tín hiệu và lệnh khởi động/dừng của service manager nếu chưa nắm cấu hình unit.

### 7.2. Khi Nginx được chạy trực tiếp

~~~bash
sudo nginx
sudo nginx -s reload
sudo nginx -s quit
sudo nginx -s stop
~~~

Các lệnh **-s** cần xác định đúng master thông qua PID file và cấu hình tương ứng. Nếu instance được chạy bằng file cấu hình không mặc định, có thể cần chỉ định tùy chọn **-c /path/to/nginx.conf** nhất quán khi kiểm tra/điều khiển. Một lỗi “không tìm thấy PID” không đồng nghĩa Nginx nhất thiết đã hỏng; có thể đơn giản là đang dùng nhầm config hoặc instance không chạy.

### 7.3. Khi chạy Nginx trong container

~~~bash
# Tên "web-nginx" chỉ là ví dụ.
docker exec web-nginx nginx -t
docker exec web-nginx nginx -s reload

# Lệnh này thay vòng đời cả container.
docker restart web-nginx
~~~

Container có thể không có systemd; **docker stop/restart** điều khiển tiến trình của container theo tín hiệu và thời hạn chờ do cấu hình image/runtime quyết định. Không mặc định docker stop giống nginx -s stop hay nginx -s quit. Nếu dùng Kubernetes, rollout restart thay các pod theo chiến lược triển khai; nó cũng khác với việc gửi HUP tới Nginx đang chạy trong một pod.

Reload chỉ đọc được file cấu hình thực sự nhìn thấy từ tiến trình; nếu config nằm trong image bất biến hoặc volume chưa cập nhật, reload không tự tải phiên bản mới từ hệ thống quản lý bên ngoài.

## 8. Quy trình sửa cấu hình đúng cách

Giả sử bạn đổi một location /api/ để chuyển request tới nhóm upstream mới. Quy trình vận hành điển hình là:

~~~mermaid
flowchart TD
    A["Sửa file cấu hình"] --> T["nginx -t"]
    T --> Q{"Hợp lệ?"}
    Q -->|"Không"| E["Đọc lỗi, sửa lại config"]
    E --> T
    Q -->|"Có"| R["Reload đúng master/service"]
    R --> L["Xem log và kiểm tra trạng thái"]
    L --> H{"Request mới hoạt động đúng?"}
    H -->|"Có"| OK["Hoàn tất"]
    H -->|"Không"| F["Phân tích và khôi phục cấu hình ổn định"]
~~~

### Bước 1 — Xác định file config của instance

Trên nhiều bản cài bằng package, file chính nằm ở **/etc/nginx/nginx.conf** và include các cấu hình con; đường dẫn thực tế phụ thuộc bản cài. Chạy:

~~~bash
sudo nginx -t

# Chỉ dùng khi cần đối chiếu toàn bộ cấu hình và file include.
# Đầu ra có thể chứa thông tin nhạy cảm; tránh chia sẻ công khai.
sudo nginx -T
~~~

Đừng chỉ nhìn một file rời trên đĩa rồi giả định đó là file mà master đang dùng.

### Bước 2 — Sửa và kiểm tra cấu hình

Ví dụ một đoạn bên trong server block:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;
}
~~~

Sau khi sửa, chạy **nginx -t**. Nếu lệnh thất bại, đọc rõ file, dòng và nguyên nhân được báo, sửa lại rồi kiểm tra tiếp. Không dùng restart để thử một cấu hình chưa hợp lệ.

Kiểm tra cú pháp thành công **chưa chứng minh backend có thể kết nối**, DNS đã trỏ đúng, chứng chỉ phù hợp tên miền hoặc route API trả kết quả đúng; đó là việc của kiểm tra sau triển khai.

### Bước 3 — Reload và kiểm tra kết quả thật

~~~bash
sudo systemctl reload nginx
systemctl is-active nginx
sudo tail -n 80 /var/log/nginx/error.log
sudo journalctl -u nginx -n 80 --no-pager

# Tên miền và endpoint chỉ dùng minh họa.
curl -i https://shop.example.test/api/health
~~~

Nếu không dùng systemd, thay lệnh reload bằng **sudo nginx -s reload** với đúng instance. Không cần gọi cả hai lệnh liên tiếp khi chúng cùng gửi HUP tới một master.

Kiểm tra **Host**, status code, HTTP response, log error và log của backend. Khi thay proxy_pass, kiểm tra backend thực nhận đường dẫn nào. Khi thay TLS, xác minh chứng chỉ mới cho đúng tên miền; không che lỗi TLS bằng cách bỏ kiểm tra chứng chỉ phía client.

### Bước 4 — Khi kết quả sai

Nếu master không nạp được config mới, log sẽ giúp xác định lỗi và bản cũ có thể vẫn đang chạy. Nếu config mới đã được nạp nhưng định tuyến sai, có thể khôi phục **nội dung cấu hình đã biết hoạt động**, chạy nginx -t rồi reload lại.

Nếu backend đang lỗi SQL, connection pool hoặc không lắng nghe cổng upstream, sửa nguyên nhân ở backend/mạng; thao tác reload Nginx chỉ nạp cấu hình proxy, không làm dịch vụ nghiệp vụ tự khỏe lại.

## 9. Những lưu ý với kết nối dài và “không gián đoạn”

Ở HTTP request ngắn, reload thường ít gây ảnh hưởng vì worker cũ hoàn tất nhanh và worker mới nhận request mới. Với **WebSocket, gRPC streaming hoặc SSE**, kết nối có thể kéo dài hàng phút/hàng giờ:

| Thao tác | Khả năng ảnh hưởng đến kết nối kéo dài |
| --- | --- |
| stop | Có thể ngắt ngay khi tiến trình dừng nhanh |
| quit | Worker chờ dừng êm, nhưng manager/timeout có thể buộc đóng |
| reload | Worker cũ tiếp tục giữ kết nối đã nhận, nhưng có thể phải đóng khi hết worker_shutdown_timeout |
| restart | Tiến trình/dịch vụ đổi vòng đời, client cần có chiến lược reconnect |

Với hệ thống chat, sự kiện thời gian thực hoặc upload lớn, cần thiết kế **reconnect**, **retry an toàn**, lưu trạng thái ứng dụng và quy trình drain ở tầng triển khai. Nginx không thể bảo đảm nghiệp vụ tiếp tục chính xác sau một kết nối bị mất: ví dụ POST thanh toán hoặc phát sự kiện cần có idempotency hay cơ chế xử lý lặp ở backend.

Reload cũng không cam kết tuyệt đối “zero downtime” khi cần mở cổng mới, có xung đột socket, thiếu tài nguyên, lỗi quyền hoặc thành phần giám sát chủ động can thiệp. Nên quan sát lưu lượng và log trong giai đoạn đổi worker.

## 10. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| nginx -t báo lỗi | Kiểm tra cú pháp, include, file chứng chỉ, quyền đọc, thông báo file/dòng |
| nginx -s reload không tìm thấy PID | Nginx có đang chạy không; PID file và đường dẫn config có đúng instance không |
| Lệnh reload báo đã gửi tín hiệu nhưng config không đổi | Kiểm tra error log, file thực sự được master đọc, kết quả HTTP và cache client/CDN |
| Restart xong Nginx không lên | Xem systemctl status, journalctl, lỗi bind cổng, quyền/file và cấu hình mới |
| Sau reload còn worker cũ | Có thể còn các kết nối đang hoạt động; xét worker_shutdown_timeout |
| WebSocket bị ngắt khi restart | Kiểm tra chính sách dừng và khả năng client reconnect |
| 502 vẫn xảy ra sau reload | Xem error log kết nối upstream, cổng/backend có hoạt động, log ứng dụng |
| Không dùng được systemctl reload | Xem ExecReload trong service unit, lựa chọn công cụ điều khiển đúng |
| Quit kéo dài bất thường | Kiểm tra streaming, client chậm, timeout của service/container |
| Thay listen rồi reload thất bại | Kiểm tra cổng đã bị chiếm, quyền mở socket và khả năng mở tài nguyên |

Một câu cần ghi nhớ: **nginx -t kiểm tra khả năng đọc/cú pháp cấu hình, còn curl và log kiểm tra hành vi thật khi ứng dụng chạy.** Không thể thay thế hai nhóm kiểm tra này cho nhau.

## 11. Chọn thao tác theo tình huống

| Tình huống | Lựa chọn hợp lý |
| --- | --- |
| Thêm virtual host hoặc đổi location/proxy_pass | **nginx -t**, sau đó **reload** |
| Đổi nhóm upstream hoặc giới hạn rate/timeout | **nginx -t**, sau đó **reload** |
| Nạp chứng chỉ TLS mới từ file | Xác minh file, **nginx -t**, sau đó **reload** |
| Sửa cache hoặc log_format | **nginx -t**, sau đó **reload** |
| Cần tắt để bảo trì, muốn các request cũ có cơ hội hoàn tất | **quit** hoặc cơ chế dừng êm của service manager |
| Cần dừng tiến trình nhanh | **stop** |
| Cần tạo vòng đời master mới theo quy trình quản trị | **restart** qua service manager |
| Service đang tắt, cần bật Nginx | **start**, không phải reload |
| Chỉ cần mở lại file log sau log rotation | **nginx -s reopen**, không cần restart |
| Backend vừa triển khai code mới, không đổi config proxy | Thường **không cần reload Nginx** |
| nginx -t lỗi | **Sửa cấu hình rồi kiểm tra lại**, chưa reload/restart |

Hai câu hỏi để quyết định: **Bạn muốn Nginx tiếp tục nhận lưu lượng hay chủ động ngừng phục vụ?** Và **thứ được thay đổi là file cấu hình proxy, tiến trình Nginx hay ứng dụng phía sau?**

## 12. Thực hành trên môi trường thử nghiệm

Các bài sau dành cho môi trường thực hành có quyền sửa cấu hình và điều khiển Nginx. Không thử stop/quit/restart ngẫu nhiên trên server đang phục vụ người dùng thật.

### Bài A — Quan sát hiệu ứng reload

Trong server block của môi trường thực hành, thêm một route chỉ phục vụ nội dung tĩnh:

~~~nginx
location = /_lab/nginx {
    default_type text/plain;
    return 200 "nginx-lab-v1\n";
}
~~~

Kiểm tra, reload và gọi route:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -i http://127.0.0.1/_lab/nginx
~~~

Đổi **nginx-lab-v1** thành **nginx-lab-v2** trong cấu hình, thực hiện nginx -t và reload rồi gọi curl lần nữa. Địa chỉ minh họa ở trên giả định server block thực hành nhận HTTP trên 127.0.0.1:80; nếu dùng tên miền, cổng hoặc HTTPS khác, sửa URL và Host cho đúng. Kết quả mong đợi là nội dung mới xuất hiện mà không phải restart dịch vụ.

### Bài B — Nhận biết rủi ro khi config lỗi

Trong môi trường thử nghiệm, cố ý đặt một chỉ thị sai cú pháp trong file đang chỉnh và chạy:

~~~bash
sudo nginx -t
~~~

Quan sát thông báo file/dòng lỗi. Khôi phục nội dung hợp lệ, chạy lại nginx -t rồi reload. Mục tiêu là hiểu vì sao **test trước**, sau đó **reload**, an toàn hơn cách restart vội khi config chưa được kiểm tra.

### Bài C — Quan sát PID qua reload

~~~bash
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
sudo nginx -t
sudo nginx -s reload
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
~~~

Thông thường **PID master giữ nguyên**, trong khi PID của các worker thay đổi. Nếu worker cũ đã thoát nhanh, có thể không kịp nhìn thấy hai nhóm cùng lúc; điều này không phải lỗi. Với kết nối dài, worker cũ có thể còn tồn tại một thời gian.

### Bài D — Đánh giá tác động lên WebSocket

Giả sử trình duyệt đang chat qua một kết nối WebSocket tới Nginx và backend, hãy dự đoán:

1. Nếu gọi **nginx -s stop**, kết nối hiện tại có được bảo đảm hoàn tất không?
2. Nếu gọi **nginx -s quit**, worker có thể phải chờ lâu vì sao?
3. Nếu gọi **nginx -s reload**, kết nối hiện tại do worker cũ hay worker mới phục vụ?
4. Nếu gọi **systemctl restart nginx**, client nên chuẩn bị cơ chế gì?

Gợi ý: stop có thể cắt kết nối; quit cố dừng êm nhưng bị giới hạn bởi kết nối và timeout; reload chuyển giao qua worker mới trong khi worker cũ xử lý kết nối đang có; restart thay vòng đời dịch vụ nên client cần có cơ chế reconnect và backend cần quản lý trạng thái/khôi phục an toàn.

## 13. Tự kiểm tra kiến thức

1. Vì sao thay đổi một location thông thường nên dùng reload thay vì restart?
2. Tín hiệu TERM, QUIT và HUP tương ứng với thao tác nào?
3. Khi reload thành công, master và worker cũ/mới thay đổi ra sao?
4. Nếu cấu hình mới không thể áp dụng, Nginx thường làm gì với cấu hình cũ?
5. Vì sao dòng **signal process started** không đủ để khẳng định cấu hình mới hoạt động?
6. Lệnh **nginx -s restart** có hợp lệ không? Lệnh nào thực hiện restart trên systemd?
7. **systemctl stop nginx** có chắc chắn giống **nginx -s stop** không? Muốn biết hãy kiểm tra ở đâu?
8. Vì sao WebSocket có thể bị đóng sau reload dù reload được gọi là graceful?
9. Khi đổi chứng chỉ TLS, cần kiểm tra điều gì bên cạnh kết quả nginx -t?
10. Vì sao không nên restart Nginx chỉ để khắc phục lỗi 500 do truy vấn database của backend?

Trong vận hành Nginx, **stop = dừng nhanh; quit = dừng êm; reload = nạp lại cấu hình và chuyển giao worker khi vẫn duy trì dịch vụ; restart = dừng rồi khởi động lại theo bộ quản lý tiến trình**. Phân biệt rõ tác động lên master, worker, các kết nối còn mở và cấu hình đang hiệu lực giúp vận hành web server/reverse proxy ổn định hơn khi thay đổi upstream, TLS, cache, kiểm soát truy cập và giới hạn lưu lượng.
