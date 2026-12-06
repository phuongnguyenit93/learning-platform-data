# Khởi động, dừng và kiểm tra dịch vụ qua systemd

## 1. Mục tiêu và bối cảnh

Khi triển khai Nginx trên một máy Linux sử dụng **systemd**, người quản trị cần biết cách khởi động dịch vụ, dừng có chủ đích, nạp lại cấu hình và xác minh Nginx thực sự phục vụ request. Việc thực hiện đúng các thao tác này đặc biệt quan trọng với reverse proxy: tiến trình Nginx có thể đang chạy nhưng backend lại lỗi, cổng chưa mở, hoặc virtual host/TLS được cấu hình không đúng.

Bài thuộc chương **Cài đặt** của mô-đun **NETWORK_PROXY_NGINX**. Sau bài này, người học có thể quản lý vòng đời dịch vụ Nginx trước khi thực hành web server, virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, kiểm soát truy cập và logging.

Hoàn thành bài học, người học cần:

1. Phân biệt **trạng thái đang chạy** với **thiết lập tự khởi động cùng hệ thống**.
2. Sử dụng `systemctl` để `start`, `stop`, `restart`, `reload`, `enable` và `disable` đúng mục đích.
3. Kiểm tra cú pháp Nginx trước khi nạp cấu hình và xác nhận kết quả sau thao tác.
4. Đọc được `systemctl status`, `journalctl`, error log và kiểm tra cổng/HTTP để tìm nguyên nhân sự cố.
5. Giải thích vì sao `active (running)` chưa bảo đảm website hoặc upstream hoạt động bình thường.

**Phạm vi áp dụng:** các lệnh minh họa dành cho máy Linux có systemd làm hệ thống quản lý dịch vụ và đã cài Nginx dưới dạng `nginx.service`. Nhiều bản phân phối Linux phổ biến dùng quy ước này, nhưng tên unit, đường dẫn cấu hình và chi tiết unit có thể khác tùy gói cài đặt. Container tối giản hoặc môi trường chạy Nginx trực tiếp thường không chạy systemd làm PID 1; ở đó cần dùng cơ chế quản lý tiến trình của môi trường tương ứng.

## 2. systemd và dịch vụ Nginx liên hệ với nhau như thế nào?

**systemd** là hệ thống khởi tạo và quản lý dịch vụ trên nhiều bản phân phối Linux. Công cụ `systemctl` gửi yêu cầu đến systemd để điều khiển **unit**, trong bài này là service unit `nginx.service`.

~~~mermaid
flowchart TB
    O["Người vận hành"] -->|"systemctl start / stop / reload"| S["systemd - service manager"]
    S -->|"Quản lý vòng đời"| N["nginx.service"]
    N --> M["Nginx master process"]
    M --> W1["Worker 1"]
    M --> W2["Worker 2"]
    W1 --> B["Backend / tệp tĩnh"]
    W2 --> B
    O -->|"nginx -t"| C["Kiểm tra file cấu hình Nginx"]
    O -->|"curl, ss"| H["Kiểm tra cổng và HTTP thực tế"]
~~~

Với mô hình Nginx thông thường, **master process** quản lý các worker; các worker xử lý phần lớn kết nối. systemd giám sát dịch vụ theo thông tin trong unit file, thực hiện thao tác bắt đầu, dừng hoặc reload theo các lệnh `ExecStart`, `ExecStop`, `ExecReload` hoặc cơ chế tương ứng mà unit định nghĩa.

Ba thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **systemd** | Quản lý vòng đời và trạng thái service unit | `systemctl restart nginx` |
| **Nginx** | Đọc cấu hình, lắng nghe cổng, xử lý HTTP/TLS và reverse proxy | `nginx -t`, `server { ... }` |
| **Client/Backend** | Gửi request hoặc xử lý request được proxy chuyển tiếp | `curl` gửi request; ứng dụng ở cổng 3000 |

Lệnh `systemctl reload nginx` yêu cầu **service manager** thực hiện cơ chế reload của unit Nginx; lệnh `nginx -s reload` gửi tín hiệu điều khiển trực tiếp theo cơ chế của Nginx. Trong bài thực hành trên máy có systemd, ưu tiên sử dụng `systemctl` để thao tác đồng nhất với service mà hệ điều hành đang quản lý.

### Unit file là gì?

Unit file mô tả cách systemd vận hành một dịch vụ. Xem định nghĩa thực tế bằng:

~~~bash
systemctl cat nginx.service
~~~

Với một service thông thường, có thể bắt gặp các mục:

~~~ini
[Unit]
Description=nginx - high performance web server
After=network.target

[Service]
Type=forking
ExecStartPre=/usr/sbin/nginx -t
ExecStart=/usr/sbin/nginx
ExecReload=/bin/kill -s HUP $MAINPID

[Install]
WantedBy=multi-user.target
~~~

**Đây là ví dụ cấu trúc để đọc hiểu, không phải unit file chuẩn áp dụng cho mọi distro.** Các bản đóng gói có thể khác `Type`, đường dẫn binary, PID file và lệnh reload. Không sao chép ví dụ để ghi đè unit thật nếu chưa kiểm tra unit đã cài.

- `[Unit]` mô tả dịch vụ, thứ tự và quan hệ phụ thuộc.
- `[Service]` mô tả cách khởi chạy, dừng, nạp lại và theo dõi tiến trình.
- `[Install]` cung cấp thông tin phục vụ việc `enable` trong quá trình khởi động hệ thống.

Nếu sửa nội dung **unit file** hoặc drop-in của systemd, chạy `sudo systemctl daemon-reload` để systemd đọc lại định nghĩa unit; thao tác này **khác** với reload cấu hình `nginx.conf`. Trong bài học, người vận hành chủ yếu sửa cấu hình Nginx rồi chạy `nginx -t` và `systemctl reload nginx`.

## 3. Kiểm tra Nginx đã được systemd quản lý hay chưa

Mở terminal trên máy Linux được cài Nginx. Có thể kiểm tra các thông tin cơ bản theo thứ tự:

~~~bash
# Systemd có nhận diện unit dịch vụ hay không?
systemctl status nginx.service --no-pager

# Xem unit gốc cùng các drop-in (nếu có).
systemctl cat nginx.service

# Xem phiên bản Nginx đang gọi qua PATH.
nginx -v
~~~

Nếu Nginx binary không nằm trong `PATH` của người dùng hiện tại, lệnh cuối có thể báo không tìm thấy; điều này **không đủ** để kết luận Nginx chưa được cài. Kiểm tra unit để biết đường dẫn executable thực tế.

Ví dụ một phần kết quả `systemctl status nginx` khi dịch vụ đang chạy:

~~~text
● nginx.service - A high performance web server and reverse proxy server
     Loaded: loaded (.../nginx.service; enabled; ...)
     Active: active (running) since ...
   Main PID: 1234 (nginx)
      Tasks: ...
     CGroup: ...
             ├─1234 nginx: master process ...
             ├─1235 nginx: worker process
             └─1236 nginx: worker process
~~~

Diễn giải:

- **Loaded: loaded**: systemd đã tải được định nghĩa unit.
- **enabled** trong dòng `Loaded`: unit được cấu hình tham gia quá trình tự khởi động theo các quan hệ install; không khẳng định nó đang chạy.
- **Active: active (running)**: systemd đánh giá dịch vụ đang chạy tại thời điểm kiểm tra.
- **Main PID**: tiến trình chính mà systemd đang theo dõi. Với cấu hình Nginx master/worker phổ biến, thường là master.
- **CGroup**: nhóm các tiến trình được systemd gắn với unit.

Các dòng hiển thị phụ thuộc phiên bản systemd, bản phân phối và cấu hình unit. Trạng thái có thể là `inactive (dead)`, `activating`, `deactivating` hoặc `failed`.

### Hai câu hỏi khác nhau: đang chạy hay tự khởi động?

~~~bash
systemctl is-active nginx.service
systemctl is-enabled nginx.service
~~~

| Câu hỏi | Lệnh | Kết quả thường gặp |
| --- | --- | --- |
| Nginx **đang chạy không**? | `systemctl is-active nginx` | `active`, `inactive`, `failed` hoặc trạng thái khác. |
| Nginx **được bật tự khởi động không**? | `systemctl is-enabled nginx` | `enabled`, `disabled`, `static`, `masked` hoặc trạng thái khác. |

Một dịch vụ có thể **đang chạy nhưng disabled**: nó đã được khởi động thủ công, nhưng cấu hình enable không yêu cầu tự chạy ở lần khởi động hệ thống tiếp theo. Ngược lại, dịch vụ **enabled nhưng inactive** có thể đã được cấu hình tự khởi động nhưng hiện bị dừng hoặc không khởi động thành công.

Có thể xem trực tiếp những thuộc tính hữu ích khi chẩn đoán:

~~~bash
systemctl show nginx.service \
  -p LoadState -p ActiveState -p SubState \
  -p UnitFileState -p MainPID -p Result \
  -p ExecStart -p ExecReload
~~~

Đừng suy luận Nginx đã phục vụ được website chỉ từ một dòng `active`: trạng thái service mới phản ánh phần quản lý tiến trình.

## 4. Các thao tác systemctl cần nắm

Các lệnh sau thường yêu cầu quyền quản trị vì làm thay đổi trạng thái dịch vụ. Dùng `sudo` nếu tài khoản được cấp quyền phù hợp.

| Lệnh | Hiệu quả | Dùng khi nào? |
| --- | --- | --- |
| `sudo systemctl start nginx` | Yêu cầu khởi động service nếu chưa chạy. | Bắt đầu phục vụ Nginx. |
| `sudo systemctl stop nginx` | Yêu cầu dừng service. | Bảo trì có chủ đích hoặc ngừng phục vụ. |
| `sudo systemctl restart nginx` | Dừng và khởi động lại service. | Cần tạo lại tiến trình, chấp nhận gián đoạn. |
| `sudo systemctl reload nginx` | Yêu cầu Nginx nạp lại cấu hình theo cơ chế reload unit cung cấp. | Áp dụng thay đổi cấu hình với mục tiêu duy trì kết nối hiện có. |
| `sudo systemctl enable nginx` | Bật cơ chế tự khởi động theo install configuration của unit. | Muốn Nginx được kích hoạt ở các lần boot phù hợp. |
| `sudo systemctl disable nginx` | Gỡ cấu hình tự khởi động do enable tạo ra. | Không muốn unit tự chạy theo cơ chế enable đó. |
| `sudo systemctl enable --now nginx` | Enable và đồng thời khởi động ngay. | Sau khi cài đặt và kiểm tra cấu hình lần đầu. |
| `systemctl status nginx --no-pager` | Xem trạng thái service, PID và thông tin log gần đây. | Kiểm tra nhanh. |
| `sudo systemctl reset-failed nginx` | Xóa trạng thái failed được ghi nhận, nếu có. | Sau khi đã sửa nguyên nhân và muốn làm sạch trạng thái lỗi. |

**Phân biệt ba cặp dễ lẫn:**

- `start` thay đổi trạng thái chạy **ngay lúc này**; `enable` thay đổi cơ chế tự khởi động **trong tương lai**. `enable` đơn lẻ không tương đương `start`.
- `stop` dừng dịch vụ **ngay lúc này**; `disable` bỏ cấu hình tự khởi động nhưng **không dừng** một dịch vụ đang chạy.
- `reload` cố gắng áp dụng cấu hình mới qua cơ chế reload của Nginx; `restart` khởi tạo lại vòng đời service và có thể làm rớt kết nối đang hoạt động.

`systemctl mask nginx` là biện pháp ngăn unit được khởi động qua systemd ở mức mạnh hơn disable. Chỉ dùng khi thực sự cần chặn khởi động; có thể bỏ mask bằng `sudo systemctl unmask nginx`. Không cần thao tác này cho quy trình quản lý Nginx thông thường.

## 5. Quy trình khởi động Nginx lần đầu

Giả sử Nginx đã được cài từ gói distro, unit `nginx.service` tồn tại và máy có quyền dùng cổng cần lắng nghe.

### Bước 1: Kiểm tra cấu hình trước khi chạy

~~~bash
sudo nginx -t
~~~

Ví dụ khi thành công:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

`nginx -t` kiểm tra cú pháp và cố gắng mở những tài nguyên cấu hình cần thiết. Một cấu hình có thể hợp lệ về cú pháp nhưng vẫn không hoạt động đúng trong thực tế, chẳng hạn backend chưa chạy hoặc request không khớp virtual host mong muốn. Vì vậy `-t` là **điều kiện cần trước khi nạp cấu hình**, còn kiểm tra hoạt động thực tế sẽ làm ở bước sau.

Đường dẫn cấu hình mặc định tùy bản đóng gói. Nếu unit chạy Nginx với tùy chọn `-c` hoặc `-p` riêng, hãy bảo đảm lệnh kiểm tra dùng đúng bộ cấu hình của unit.

### Bước 2: Khởi động service

~~~bash
sudo systemctl start nginx.service
~~~

Lệnh không in gì khi thành công là bình thường. Sau đó kiểm tra:

~~~bash
systemctl is-active nginx.service
systemctl status nginx.service --no-pager
~~~

Nếu `is-active` trả về `active`, systemd đã xác nhận service đang ở trạng thái hoạt động. Nếu `start` trả lỗi, giữ nguyên thông báo lỗi để chẩn đoán bằng `journalctl` và error log; không lặp lại khởi động một cách mù quáng.

### Bước 3: Bật tự khởi động nếu phù hợp

~~~bash
sudo systemctl enable nginx.service
systemctl is-enabled nginx.service
~~~

Để vừa bật tự khởi động vừa bắt đầu ngay một service chưa chạy, có thể dùng:

~~~bash
sudo systemctl enable --now nginx.service
~~~

Khi đang quản lý server production, hãy thực hiện theo chính sách triển khai và quyền vận hành của hệ thống; không cần tự bật service nếu nền tảng/container dùng cơ chế khởi động khác.

### Bước 4: Kiểm tra cổng lắng nghe

~~~bash
sudo ss -ltnp
~~~

Trong kết quả, tìm những socket Nginx đã cấu hình, chẳng hạn `0.0.0.0:80`, `[::]:80`, `0.0.0.0:443` hoặc `127.0.0.1:8080`. Không phải cài đặt Nginx nào cũng lắng nghe cả 80 và 443; điều này phụ thuộc `listen` trong các virtual host.

Ý nghĩa của các cờ:

- `-l`: hiển thị socket đang lắng nghe.
- `-t`: TCP; hầu hết các ví dụ HTTP/1.1, HTTP/2 qua TCP và HTTPS qua TCP đều dùng dạng này.
- `-n`: không phân giải tên thành hostname.
- `-p`: hiển thị tiến trình liên quan khi có đủ quyền.

Nếu đang kiểm tra HTTP/3/QUIC, cần xem cả UDP, ví dụ `sudo ss -lunp` cho UDP listener tương ứng. Lệnh `ss` kiểm tra socket **trên máy**; nó không chứng minh firewall hay mạng ngoài cho phép truy cập.

### Bước 5: Gửi request HTTP thật

Nếu virtual host đang nghe trên cổng 80 tại máy cục bộ:

~~~bash
curl -i http://127.0.0.1/
~~~

Nhận `200 OK`, `301` hoặc `302` có thể là hành vi hợp lệ tùy cấu hình. `404` cũng chứng minh đã có HTTP response, nhưng nội dung/đường dẫn có thể không như mong đợi. `Connection refused` gợi ý không có tiến trình lắng nghe ở địa chỉ/cổng đã thử, hoặc có vấn đề tại tầng kết nối.

Nếu Nginx phân biệt virtual host theo hostname, gửi request chứa tên miền đúng:

~~~bash
curl -i -H "Host: app.example.test" http://127.0.0.1/
~~~

Với HTTPS, lựa chọn chứng chỉ thường phụ thuộc **TLS SNI**, nên chỉ đặt header `Host` chưa đủ. Để thử tên miền có IP trỏ về localhost và vẫn giữ hostname cho TLS:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

Lệnh HTTPS yêu cầu Nginx lắng nghe cổng 443 và chứng chỉ hợp lệ cho `app.example.test`, được máy thử tin cậy. Tên `.test` chỉ dùng làm tên minh họa; nếu dùng chứng chỉ thử nghiệm tự ký, hãy cấu hình nguồn tin cậy thử nghiệm phù hợp thay vì vô hiệu hóa kiểm tra TLS trong quy trình vận hành.

## 6. Reload cấu hình Nginx an toàn

Một thay đổi phổ biến là chỉnh `server_name`, `location`, `proxy_pass`, `upstream`, cấu hình TLS hoặc giới hạn lưu lượng. Thông thường, muốn áp dụng thay đổi này mà giảm nguy cơ cắt kết nối hiện có, dùng quy trình **kiểm tra → reload → xác minh**.

~~~mermaid
flowchart TD
    A["Thay đổi cấu hình Nginx"] --> B["sudo nginx -t"]
    B --> C{"Kiểm tra thành công?"}
    C -->|"Không"| D["Đọc lỗi, sửa cấu hình, kiểm tra lại"]
    D --> B
    C -->|"Có"| E["sudo systemctl reload nginx"]
    E --> F["systemctl status + journalctl"]
    F --> G["curl đúng host, đường dẫn, giao thức"]
    G --> H{"Hoạt động đúng?"}
    H -->|"Có"| I["Hoàn tất áp dụng"]
    H -->|"Không"| J["Kiểm tra log và thay đổi gần nhất"]
~~~

### Quy trình đề xuất

~~~bash
# 1. Kiểm tra cấu hình.
sudo nginx -t

# 2. Chỉ reload khi lệnh kiểm tra phía trên thành công.
sudo systemctl reload nginx.service

# 3. Kiểm tra trạng thái service.
systemctl status nginx.service --no-pager

# 4. Xem những thông báo hệ thống gần đây.
sudo journalctl -u nginx.service -n 50 --no-pager

# 5. Thử lại endpoint thực tế.
curl -i http://127.0.0.1/
~~~

Các lệnh ở trên mô tả **các bước liên tiếp có điều kiện**; đừng sao chép chạy không kiểm tra exit code của `nginx -t`. Với kịch bản tự động hóa, cần dừng quy trình nếu kiểm tra cấu hình thất bại.

### Reload làm gì với các kết nối đang hoạt động?

Trong cơ chế Nginx thông thường, master nhận tín hiệu reload, kiểm tra cấu hình mới và khởi tạo worker mới nếu cấu hình phù hợp. Worker cũ có thể tiếp tục hoàn thành các request hoặc kết nối đang quản lý trong giai đoạn thoát mềm. Vì vậy reload thường giảm gián đoạn so với restart.

Tuy nhiên, **“reload không gián đoạn” không phải cam kết tuyệt đối**. Kết nối dài như WebSocket, HTTP/2, gRPC streaming hay request đang truyền dữ liệu lớn có thể chịu ảnh hưởng bởi quá trình worker cũ thoát và các thời gian chờ được cấu hình, trong đó có `worker_shutdown_timeout`. Ngoài ra, nếu thay đổi đích backend, chứng chỉ hoặc cấu hình mạng, request mới có thể có hành vi khác ngay sau reload.

Hãy kiểm tra unit thực tế có hỗ trợ reload:

~~~bash
systemctl show nginx.service -p ExecReload
systemctl cat nginx.service
~~~

Nếu systemd báo unit không thể reload, cần đọc định nghĩa unit và quy trình của bản đóng gói đó; không được mặc định một service bất kỳ đều hỗ trợ `reload`.

### Khi nào dùng restart?

`sudo systemctl restart nginx` phù hợp khi cần khởi tạo lại toàn bộ service theo quy trình đã chuẩn bị, chẳng hạn khi cập nhật binary/hạ tầng yêu cầu restart hoặc khi service đang ở trạng thái không thể áp dụng reload như dự kiến. Restart có thể đóng các kết nối đang mở, nên cân nhắc lưu lượng và yêu cầu sẵn sàng.

`restart` không khắc phục nguyên nhân cấu hình sai. Nếu cấu hình mới không hợp lệ hoặc cổng bị chiếm, restart có thể khiến Nginx dừng mà không khởi động lại được. Đó là lý do phải **kiểm tra cấu hình trước** và chỉ restart khi thực sự cần.

## 7. Dừng, khởi động lại và điều khiển tự khởi động

### Dừng dịch vụ có chủ đích

~~~bash
sudo systemctl stop nginx.service
systemctl is-active nginx.service
~~~

Khi dừng thành công, trạng thái thường chuyển sang `inactive`. Tuy nhiên unit có thể vẫn `enabled`; lần boot sau hệ thống vẫn có thể khởi chạy Nginx theo cấu hình install hiện tại.

Dừng service ở máy đang là reverse proxy công khai sẽ khiến client không thể kết nối qua cổng của Nginx, trừ khi có lớp định tuyến khác tiếp nhận. Các kết nối dài đang hoạt động có thể bị ảnh hưởng. Vì vậy dừng thủ công cần phù hợp với lịch bảo trì hoặc phương án điều phối lưu lượng.

### Khởi động trở lại

~~~bash
sudo systemctl start nginx.service
systemctl is-active nginx.service
~~~

### Khởi động lại

~~~bash
sudo nginx -t
sudo systemctl restart nginx.service
systemctl status nginx.service --no-pager
~~~

Nếu dịch vụ từng `failed`, sau khi xử lý nguyên nhân lỗi có thể dùng `reset-failed` để xóa trạng thái lỗi ghi nhớ. `reset-failed` **không sửa file cấu hình và không tự khởi động dịch vụ**.

### Tắt cơ chế tự khởi động

~~~bash
sudo systemctl disable nginx.service
systemctl is-enabled nginx.service
~~~

`disable` không tương đương `stop`. Nếu muốn cả dừng dịch vụ hiện tại và bỏ tự khởi động, có thể thao tác rõ từng bước hoặc dùng `sudo systemctl disable --now nginx.service` trên systemd hỗ trợ tùy chọn này. Hãy xác nhận tác động trước khi dùng trên máy đang phục vụ lưu lượng.

## 8. Đọc nhật ký để hiểu vì sao service khởi động hoặc reload thất bại

Có hai nhóm log phải phân biệt:

1. **Log của service manager**: cho biết systemd đã thực thi lệnh gì, tiến trình khởi động/thất bại và các thông báo được chuyển vào journal. Truy vấn bằng `journalctl`.
2. **Log của Nginx**: error log ghi sự cố của Nginx; access log ghi request theo cấu hình. Vị trí log phụ thuộc cấu hình, ví dụ `/var/log/nginx/error.log` và `/var/log/nginx/access.log` trong nhiều bản đóng gói.

### Kiểm tra journal của unit Nginx

~~~bash
# Một số bản ghi mới nhất liên quan đến unit.
sudo journalctl -u nginx.service -n 100 --no-pager

# Chỉ xem từ lần boot hiện tại.
sudo journalctl -u nginx.service -b --no-pager

# Xem các bản ghi từ thời điểm xác định.
sudo journalctl -u nginx.service --since "2026-12-06 09:00:00" --no-pager

# Theo dõi bản ghi mới khi đang xử lý lỗi; dừng bằng Ctrl+C.
sudo journalctl -fu nginx.service
~~~

Thời điểm ở lệnh `--since` là **ví dụ**: thay bằng mốc lỗi thực tế và xác nhận múi giờ của máy. Journal không nhất thiết chứa toàn bộ Nginx access log hoặc error log, vì Nginx thường ghi log vào tệp riêng tùy cấu hình.

### Kiểm tra error log

Nếu Nginx đang dùng đường dẫn log mặc định phổ biến trên Linux:

~~~bash
sudo tail -n 100 /var/log/nginx/error.log
~~~

Nếu tệp không tồn tại, đừng tự tạo và mặc định hệ thống đã lỗi. Hãy tìm directive `error_log` trong cấu hình thực sự được nạp. Có thể xem toàn bộ cấu hình sau khi Nginx ghép các tệp include bằng:

~~~bash
sudo nginx -T
~~~

`nginx -T` vừa kiểm tra cấu hình vừa in ra cấu hình đã đọc; **đầu ra có thể chứa bí mật được nhúng trong cấu hình**, chẳng hạn token hoặc thông tin xác thực. Chỉ chạy/xuất đầu ra ở môi trường có quyền phù hợp và không dán nguyên văn lên nơi công khai.

### Đọc thông điệp lỗi theo tầng

| Dấu hiệu | Tầng cần kiểm tra | Cách tiếp cận |
| --- | --- | --- |
| `Failed to start nginx.service` trong journal | systemd / quy trình khởi động | Xem lỗi cụ thể sau thông điệp, exit code và kết quả `nginx -t`. |
| `unknown directive`, `unexpected "}"` | Cú pháp cấu hình Nginx | Dùng vị trí file/dòng do `nginx -t` trả về để sửa. |
| `bind() ... failed (98: Address already in use)` | Socket và cổng lắng nghe | Kiểm tra ai chiếm IP/cổng bằng `ss`; xem cấu hình `listen` trùng lặp. |
| `cannot load certificate` hoặc lỗi khóa riêng | Tệp TLS, quyền truy cập hoặc định dạng | Xác nhận file chứng chỉ/khóa và quyền đọc phù hợp. |
| `permission denied` | Quyền file, directory, cổng, chính sách bảo mật | Kiểm tra quyền của worker, thư mục cache/log, và SELinux/AppArmor khi áp dụng. |
| HTTP `502 Bad Gateway` | Trao đổi Nginx ↔ upstream | Xem backend có chạy và có reachable từ máy/container Nginx hay không. |
| HTTP `404` hoặc website khác dự kiến | Virtual host, `location`, `root`, `proxy_pass` | Kiểm tra `Host`, `server_name`, đường dẫn và quy tắc định tuyến. |

Mã lỗi trong hệ điều hành khác có thể không giống con số `98` trên Linux. Ý nghĩa của thông báo cụ thể quan trọng hơn việc ghi nhớ một mã số.

## 9. Chẩn đoán có hệ thống theo từng bước

Khi thấy “Nginx không hoạt động”, hãy xác định lỗi xảy ra ở bước nào: service, socket, HTTP routing, TLS hay backend.

~~~mermaid
flowchart TD
    A["Client không truy cập được website"] --> B{"systemctl is-active nginx?"}
    B -->|"Không active"| C["nginx -t, systemctl status, journalctl -u nginx"]
    B -->|"Active"| D{"ss thấy đúng địa chỉ/cổng?"}
    D -->|"Không"| E["Kiểm tra listen, cổng bị chiếm, quyền/cấu hình"]
    D -->|"Có"| F{"curl localhost với đúng Host/SNI?"}
    F -->|"Không"| G["Xem Nginx error log, TLS, virtual host"]
    F -->|"Có"| H{"Truy cập từ máy ngoài?"}
    H -->|"Không"| I["Kiểm tra firewall, network, DNS, CDN/LB"]
    H -->|"Có nhưng API lỗi"| J["Kiểm tra upstream, backend, proxy logs"]
~~~

### Trường hợp A: `Unit nginx.service could not be found`

**Khả năng:** Nginx chưa được cài thành service unit trên máy hiện tại; unit có tên khác; hoặc bạn đang ở container không chạy systemd.

**Kiểm tra:**

~~~bash
systemctl list-unit-files nginx.service
systemctl list-units --all nginx.service
ps -p 1 -o comm=
~~~

Nếu PID 1 không phải systemd trong môi trường hiện tại, `systemctl` có thể trả lỗi liên quan bus/system manager. Không cố tạo unit mới chỉ để làm cho lệnh chạy khi Nginx thực tế được quản lý bởi container runtime hoặc process supervisor khác. Nếu systemd có mặt, kiểm tra quy trình cài gói Nginx của bản phân phối đó.

### Trường hợp B: Nginx báo `failed` khi `start`

~~~bash
sudo nginx -t
systemctl status nginx.service --no-pager
sudo journalctl -u nginx.service -b -n 100 --no-pager
sudo ss -ltnp
~~~

Lỗi thường gặp:

- Cấu hình sai cú pháp hoặc tham chiếu file chứng chỉ không tồn tại.
- Cổng 80/443 đã bị tiến trình khác chiếm.
- Quyền truy cập file/log/cache hoặc chính sách hệ điều hành không phù hợp.
- Unit gọi binary hoặc đường dẫn cấu hình không giống bạn dự đoán.

Sửa nguyên nhân được chỉ ra trong log, kiểm tra lại, rồi mới `start` hoặc `restart`. Tránh dừng tiến trình khác chỉ dựa trên việc thấy một cổng bận; cần xác định đó là dịch vụ gì và ai đang sở hữu nó.

### Trường hợp C: `active (running)` nhưng truy cập HTTP không được

Đầu tiên xác định Nginx lắng nghe ở đâu:

~~~bash
sudo ss -ltnp
~~~

Tiếp theo thử trực tiếp từ máy chạy Nginx với địa chỉ, cổng và virtual host đúng:

~~~bash
curl -v -H "Host: app.example.test" http://127.0.0.1:8080/
~~~

Nếu local hoạt động nhưng bên ngoài thất bại, kiểm tra DNS, firewall của hệ điều hành, firewall/security group của nền tảng, NAT hoặc load balancer. Nếu local trả nội dung sai, kiểm tra khối `server` và `location`. Nếu local trả `502`, kiểm tra backend. Không mặc định mọi sự cố truy cập là do systemd.

### Trường hợp D: Nginx chạy nhưng reverse proxy trả `502`

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Một request tới cổng 8080 có thể được Nginx tiếp nhận thành công nhưng không chuyển tiếp được tới `127.0.0.1:3000` nếu backend chưa lắng nghe. Khi đó `systemctl is-active nginx` vẫn có thể trả `active`.

Kiểm tra từ đúng môi trường chạy Nginx:

~~~bash
curl -i http://127.0.0.1:3000/
sudo tail -n 100 /var/log/nginx/error.log
~~~

Địa chỉ `127.0.0.1` của container Nginx là loopback **của chính container đó**, không phải loopback của container backend. Với backend đặt trên container hoặc host khác, phải dùng địa chỉ có thể kết nối từ Nginx và cấu hình `proxy_pass` phù hợp.

### Trường hợp E: Reload thành công nhưng thay đổi không có hiệu lực

Kiểm tra lần lượt:

1. Bạn đã sửa đúng tệp được include trong cấu hình mà unit sử dụng chưa?
2. `sudo nginx -t` có kiểm tra đúng đường dẫn/prefix config của instance đang chạy không?
3. `systemctl reload nginx` có trả lỗi hoặc ghi cảnh báo trong journal/error log không?
4. Client có thực sự gửi đúng hostname, scheme (HTTP/HTTPS), cổng và đường dẫn không?
5. Kết quả cũ có đến từ browser cache, CDN hoặc proxy cache thay vì cấu hình mới không?

`nginx -T` và `systemctl cat nginx.service` giúp đối chiếu cấu hình Nginx với cách unit được khởi chạy. Với thay đổi ảnh hưởng đến cache, WebSocket hay gRPC, cần thử đúng loại request; một lệnh GET đơn giản chưa đủ để xác nhận toàn bộ hệ thống.

## 10. Ví dụ thực hành: khởi động và xác minh một virtual host reverse proxy

Trong môi trường lab có systemd và Nginx đã cài, giả sử một ứng dụng nội bộ phục vụ HTTP tại `127.0.0.1:3000`. Bạn muốn Nginx nghe `127.0.0.1:8080` để kiểm tra trước khi đưa vào cấu hình công khai.

Đoạn sau minh họa một **khối server** đặt trong ngữ cảnh `http` (chẳng hạn một tệp được `http` include). Đường dẫn tệp include khác nhau theo bản phân phối; chỉ thêm vào vị trí hợp lệ trong cấu hình hiện có, không ghi đè tệp hệ thống bừa bãi.

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name lab.example.test;

    access_log /var/log/nginx/lab-access.log;
    error_log  /var/log/nginx/lab-error.log warn;

    location /health-nginx {
        default_type text/plain;
        return 200 "nginx is serving requests\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Ở đây `/health-nginx` là endpoint trả trực tiếp từ Nginx, còn `/api/` được chuyển đến backend. Nhờ vậy có thể phân biệt Nginx chạy nhưng backend chưa sẵn sàng. Để kiểm tra tính sẵn sàng của toàn bộ ứng dụng, cần kiểm tra cả endpoint từ backend, không chỉ `/health-nginx`.

### Bước thực hiện

**1. Kiểm tra cú pháp cấu hình:**

~~~bash
sudo nginx -t
~~~

**2. Khởi động Nginx nếu đang dừng hoặc nạp lại nếu đang chạy:**

~~~bash
# Chỉ dùng lệnh thích hợp với trạng thái hiện tại.
sudo systemctl start nginx.service

# Nếu service đã chạy và bạn vừa sửa cấu hình hợp lệ:
sudo systemctl reload nginx.service
~~~

Hai lệnh trên thể hiện hai **tình huống thay thế**; không nhất thiết phải chạy cả hai. Không reload nếu `nginx -t` thất bại.

**3. Xác minh service và cổng:**

~~~bash
systemctl is-active nginx.service
sudo ss -ltnp
~~~

Tìm listener `127.0.0.1:8080` trong đầu ra của `ss`.

**4. Thử endpoint của chính Nginx:**

~~~bash
curl -i -H "Host: lab.example.test" \
  http://127.0.0.1:8080/health-nginx
~~~

Kết quả mong đợi khi cấu hình đúng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
...

nginx is serving requests
~~~

Dòng `...` biểu diễn các header khác có thể xuất hiện, không phải nội dung HTTP hợp lệ nguyên văn.

**5. Thử reverse proxy tới backend:**

~~~bash
curl -i -H "Host: lab.example.test" \
  http://127.0.0.1:8080/api/health
~~~

Nếu backend có endpoint `/api/health` và chạy bình thường, response sẽ do backend quyết định. Nếu backend không lắng nghe hoặc không reachable, Nginx có thể trả `502`. Nếu backend trả `404`, điều đó có thể chỉ ra endpoint không tồn tại chứ không đồng nghĩa Nginx bị dừng.

**6. Xem log khi phát sinh lỗi:**

~~~bash
sudo journalctl -u nginx.service -n 30 --no-pager
sudo tail -n 30 /var/log/nginx/lab-error.log
sudo tail -n 30 /var/log/nginx/lab-access.log
~~~

Đối chiếu timestamp và request để biết sự cố nằm ở lúc hệ thống khởi động, ở lớp proxy hay ở backend.

### Điều chỉnh khi thêm TLS, upstream, WebSocket và gRPC

Khi lab phát triển thành reverse proxy thực tế:

- Với **TLS/HTTPS**, thêm cấu hình `listen 443 ssl`, chứng chỉ và khóa; sau reload phải kiểm tra cả TLS SNI, chứng chỉ và HTTP.
- Với **upstream/balancing**, kiểm tra Nginx khởi động chỉ là bước đầu; cần xác nhận từng backend có thể nhận request và trạng thái health/failure phù hợp.
- Với **WebSocket** hoặc **gRPC streaming**, cần kiểm tra request dài và hành vi trong quá trình reload/restart, không chỉ endpoint GET ngắn.
- Với **cache**, giới hạn truy cập hoặc giới hạn lưu lượng, đối chiếu log để biết request bị phục vụ từ cache, bị từ chối bởi Nginx hay đã đi đến backend.

Tất cả tình huống đều dùng cùng nguyên tắc vận hành: **kiểm tra cấu hình → áp dụng đúng thao tác systemd → kiểm tra service → xác minh giao thức/endpoint thực tế → đọc log nếu có sai lệch**.

## 11. Bảng ghi nhớ và bài tự kiểm tra

### Bảng thao tác nhanh

| Mục tiêu | Lệnh khuyến nghị |
| --- | --- |
| Xem Nginx đang chạy hay không | `systemctl is-active nginx` |
| Xem trạng thái và PID | `systemctl status nginx --no-pager` |
| Xem có tự khởi động hay không | `systemctl is-enabled nginx` |
| Kiểm tra cấu hình trước khi áp dụng | `sudo nginx -t` |
| Khởi động service | `sudo systemctl start nginx` |
| Nạp lại cấu hình | `sudo systemctl reload nginx` |
| Khởi động lại toàn bộ | `sudo systemctl restart nginx` |
| Dừng service | `sudo systemctl stop nginx` |
| Bật tự khởi động và chạy ngay | `sudo systemctl enable --now nginx` |
| Đọc nhật ký systemd | `sudo journalctl -u nginx -b -n 100 --no-pager` |
| Xem định nghĩa service | `systemctl cat nginx.service` |
| Kiểm tra cổng TCP | `sudo ss -ltnp` |
| Kiểm tra phản hồi HTTP | `curl -i http://127.0.0.1/` |

### Câu hỏi

1. Nginx đang `active (running)` nhưng `is-enabled` trả `disabled`. Điều này có mâu thuẫn không? Nếu khởi động lại máy, có thể điều gì xảy ra?
2. Sau khi chỉnh `proxy_pass`, bạn nên chạy hai bước nào trước và ngay khi áp dụng thay đổi để giảm rủi ro gián đoạn?
3. `systemctl reload nginx` khác `systemctl daemon-reload` ở điểm nào?
4. Vì sao `systemctl is-active nginx` trả `active` nhưng client vẫn nhận HTTP `502`?
5. Nếu `curl http://127.0.0.1/` trả trang mặc định còn tên miền thật trả lỗi, bước chẩn đoán tiếp theo là gì?
6. Khi Nginx đã được `enable`, lệnh `systemctl stop nginx` có tự động tắt enable không?
7. Khi `nginx -t` báo cấu hình sai, có nên dùng `restart` để “thử cho chạy” không?
8. Sau khi đổi unit file `nginx.service` bằng cơ chế quản trị được phê duyệt, cần thao tác gì để systemd nạp lại **định nghĩa unit**?

**Gợi ý trả lời:**

1. Không mâu thuẫn: `active` phản ánh trạng thái chạy hiện tại, `disabled` phản ánh cơ chế tự khởi động. Sau reboot, Nginx có thể không được khởi động từ cơ chế enable, dù vẫn có khả năng unit được kích hoạt qua một cơ chế phụ thuộc khác.
2. Kiểm tra `sudo nginx -t`; nếu đạt, dùng `sudo systemctl reload nginx` và xác minh trạng thái/endpoint ngay sau đó.
3. `reload nginx` nạp lại cấu hình ứng dụng theo cơ chế unit; `daemon-reload` khiến systemd đọc lại unit file/drop-in.
4. Nginx có thể vẫn hoạt động nhưng không kết nối được backend hoặc backend trả phản hồi không hợp lệ.
5. Kiểm tra request với đúng `Host`, `server_name`, `listen` và, với HTTPS, SNI/chứng chỉ.
6. Không: stop và enable/disable là hai chiều trạng thái độc lập.
7. Không. Sửa lỗi rồi kiểm tra lại trước khi áp dụng thay đổi; restart có thể làm dịch vụ hiện đang hoạt động bị dừng.
8. Chạy `sudo systemctl daemon-reload` rồi kiểm tra unit, sau đó thực hiện thao tác start/restart/reload phù hợp với thay đổi cần áp dụng.

Một dịch vụ Nginx vận hành tốt cần cả **trạng thái process đúng** và **hành vi phục vụ request đúng**. `systemctl` trả lời câu hỏi về vòng đời service; `nginx -t`, `ss`, `curl` và log giúp kiểm tra cấu hình, cổng lắng nghe, virtual host và kết nối tới backend. Sử dụng chúng theo đúng thứ tự là nền tảng để triển khai và vận hành Nginx ổn định.
