# Chạy như dịch vụ và kiểm tra quá trình khởi động Nexus Repository

## 1. Mục tiêu bài học

Nexus Repository là điểm tập trung để developer và pipeline **Maven, npm, Docker** tải dependency qua proxy/group và phát hành artifact vào hosted repository. Khi máy chủ khởi động lại hoặc Nexus gặp sự cố, những luồng build, publish và deploy có thể dừng dù dữ liệu artifact vẫn còn nguyên. Vì vậy, người vận hành phải biết **đưa Nexus vào cơ chế quản lý dịch vụ**, đồng thời xác nhận rằng ứng dụng đã thực sự sẵn sàng sau khởi động.

Kết thúc bài này, bạn có thể:

- Phân biệt chạy thử ở foreground, chạy background và chạy dưới service manager.
- Cấu hình service `systemd` cho Nexus Repository 3 trên Linux với tài khoản riêng, đường dẫn và giới hạn tài nguyên phù hợp.
- Nhận biết cách cài Windows Service và nguyên tắc chạy trong Docker/Kubernetes.
- Kiểm tra theo bốn tầng: **service → tiến trình/cổng → readiness API → thao tác repository thực tế**.
- Đọc `journalctl`, `nexus.log`, `jvm.log` và `request.log` để chẩn đoán lỗi khởi động.
- Phân biệt khởi động thành công với tình trạng chỉ đọc, lỗi ghi artifact, sự cố database, blob store hoặc reverse proxy.

> **Phạm vi:** Ví dụ áp dụng cho **Sonatype Nexus Repository 3 self-hosted**. Tên file, khả năng tích hợp, Java runtime và cú pháp quản lý service có thể thay đổi theo phiên bản. Với Sonatype Cloud, nhà cung cấp quản lý vòng đời tiến trình nên thao tác trực tiếp trên hệ điều hành không áp dụng.

## 2. Tiến trình đang chạy chưa chắc dịch vụ đã sẵn sàng

Với bản phân phối Linux từ archive, script `bin/nexus` có các lệnh thông dụng:

| Lệnh/cơ chế | Ý nghĩa | Trường hợp phù hợp |
|---|---|---|
| `bin/nexus run` | Chạy ở foreground, gắn với terminal; dùng Ctrl+C khi chạy tương tác | Kiểm thử và tìm lỗi trên môi trường phù hợp |
| `bin/nexus start` | Gọi script khởi chạy ứng dụng ở background | Khởi động bằng tay hoặc do service manager gọi |
| `bin/nexus stop` | Yêu cầu ứng dụng dừng | Dừng có kiểm soát |
| `systemctl start nexus` | systemd thực hiện `ExecStart` trong unit | Vận hành Linux production |
| Windows Services | Service Control Manager quản lý service | Vận hành Windows |
| Docker/Kubernetes | Container runtime và orchestrator quản lý vòng đời container/pod | Triển khai container |

Sonatype khuyến nghị chạy Nexus Repository như **dịch vụ tự khởi động cùng hệ điều hành** cho production. Các script chạy từ terminal thuận tiện khi chẩn đoán nhưng không đủ làm cơ chế quản lý độ sẵn sàng và khả năng hồi phục.

~~~mermaid
flowchart TD
  A["OS hoặc container runtime khởi động"] --> B["Service manager gọi Nexus"]
  B --> C["JVM và tiến trình Nexus đang chạy"]
  C --> D["Ứng dụng khởi tạo dịch vụ, cấu hình và storage"]
  D --> E["HTTP listener mở"]
  E --> F{"Status read trả 200?"}
  F -->|Chưa| W["Tiếp tục quan sát log và timeout"]
  F -->|Có| G{"Status writable trả 200?"}
  G -->|Có| H["Smoke test đọc và publish nếu cần"]
  G -->|Không| I["Chỉ cho luồng đọc nếu phù hợp, điều tra write"]
~~~

Sơ đồ biểu diễn các **mốc kiểm tra**, không khẳng định trình tự vật lý cố định của mọi thành phần nội bộ. `systemctl is-active` trả `active` hoặc Windows báo `Running` chỉ xác nhận cách service manager nhìn nhận tiến trình. Nó **không phải** điều kiện đảm bảo HTTP đã phục vụ Maven/npm/Docker.

### 2.1. Bốn tầng xác minh

| Tầng | Lệnh/nguồn kiểm tra | Điều chứng minh | Giới hạn |
|---|---|---|---|
| Service manager | `systemctl status`, Windows `Get-Service` | Unit/service tồn tại và được quản lý | Không kiểm tra ứng dụng ready |
| Process & listener | PID, `ss -ltnp`, Event Viewer/JVM log | Tiến trình tồn tại, cổng có thể đã mở | Không xác nhận logic repository |
| Readiness API | `/service/rest/v1/status` và `/status/writable` | Nexus công bố sẵn sàng đọc/ghi | Không thay thế giám sát hardware, database ngoài và disk |
| Repository smoke test | Maven resolve, npm install, Docker pull, publish vào hosted lab | Luồng nghiệp vụ được kiểm tra thực tế | Chỉ đúng cho repository/credential/route đã thử |

## 3. Kiểm tra điều kiện cài đặt trước khi tạo service

Nexus có **installation directory** chứa chương trình và **data directory** chứa dữ liệu, cấu hình, nhật ký và thành phần bền vững. Với một mẫu cài bằng archive:

~~~text
/opt/sonatype/
  nexus -> /opt/sonatype/nexus-<version>/   # symlink tới version đang chạy
  nexus-<version>/
    bin/nexus
    bin/nexus.vmoptions
    bin/nexus.rc                           # có thể phải tự tạo

/opt/sonatype-work/nexus3/                 # ví dụ data directory
  log/
    nexus.log
    jvm.log
    request.log
  ...
~~~

Trong thực tế thư mục data có thể được đặt chỗ khác hoặc dùng volume/mount riêng. Đừng nhầm **installation directory** với **data directory**: cập nhật binary không phải lý do xóa dữ liệu đã phát hành. Khi backup/restore, cần quan tâm sự nhất quán giữa database, blob store và cấu hình.

Trước khi đưa service vào production, xác minh:

1. **User chạy dịch vụ:** tài khoản riêng như `nexus` với quyền tối thiểu; không chạy bằng `root`.
2. **Quyền filesystem:** user đọc/chạy được script, ghi được data/log/temp/blob store; kiểm tra mount và ACL thật.
3. **Runtime:** đúng Java được Sonatype hỗ trợ; các gói chính thức từ **Nexus 3.87.0** có **bundled Java 21**, thường không cần cài Java hệ thống riêng. Khi dùng JVM ngoài phải xem compatibility matrix của phiên bản.
4. **Tài nguyên:** RAM, IO, dung lượng ổ đĩa, inode và giới hạn file descriptor. Thiếu file descriptor có thể gây mất dữ liệu; cần cấu hình mức thích hợp.
5. **Kết nối:** cổng HTTP/HTTPS, reverse proxy, DNS, cấu hình PostgreSQL ngoài, đường tới blob storage hoặc object storage nếu có.
6. **Khôi phục:** có kế hoạch backup được kiểm chứng và quy trình rollback/restore cho hệ thống đang phục vụ CI/CD.

**Không sử dụng** ví dụ đường dẫn chứa `<version>` như lệnh shell nguyên văn; thay bằng đường dẫn thực tế đã được cài đặt. Tham khảo [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) và [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) khi có thay đổi Java.

## 4. Linux: chạy Nexus dưới systemd

Phần này giả định bản Nexus đã được giải nén/cài trong `/opt/sonatype`, có symlink `/opt/sonatype/nexus` và data directory `/opt/sonatype-work/nexus3`. Đường dẫn chỉ là **mẫu minh họa**. Không chạy đồng thời một tiến trình Nexus cũ bằng tay và service mới trên cùng dữ liệu/cổng.

### 4.1. Chuẩn bị tài khoản hệ điều hành

Kiểm tra tài khoản:

~~~bash
id nexus
readlink -f /opt/sonatype/nexus
ls -ld /opt/sonatype/nexus /opt/sonatype-work/nexus3
~~~

Nếu tài khoản chưa tồn tại và đây là máy cài mới, quản trị viên có thể tạo bằng công cụ quản lý user của hệ điều hành, ví dụ:

~~~bash
sudo useradd --system --create-home --shell /bin/bash nexus
~~~

Chỉ chạy `useradd` **một lần khi chưa có user**, chọn cấu hình shell và home theo chuẩn của tổ chức. Cho phép user truy cập installation directory và ghi vào data directory thực tế. Với **thư mục dữ liệu mới, đã được xác nhận hoàn toàn thuộc Nexus**, ví dụ lệnh cấp owner:

~~~bash
sudo chown -R nexus:nexus /opt/sonatype-work/nexus3
~~~

Đối với hệ thống đã hoạt động, cần kiểm tra ownership/ACL và mount trước khi thay đổi. Không chạy `chmod -R 777`; không chown toàn bộ `/opt` hoặc một thư mục chia sẻ. Quyền trên **đích thật của symlink** cũng phải chính xác.

### 4.2. Cấu hình tài khoản trong nexus.rc

Tại `/opt/sonatype/nexus/bin/nexus.rc`, khai báo:

~~~bash
run_as_user="nexus"
~~~

Từ **Nexus 3.80** file `nexus.rc` không còn được cung cấp sẵn trong distribution; cần **tạo file** nếu sử dụng cấu hình này. Với bản cũ, kiểm tra file có sẵn. User trong `run_as_user` và `User=` của systemd phải thống nhất. Không sao chép nguyên các cấu hình cũ mà không kiểm tra tương thích.

### 4.3. Tạo unit file

Trong `/etc/systemd/system/nexus.service`, ví dụ gần với hướng dẫn Sonatype:

~~~ini
[Unit]
Description=Sonatype Nexus Repository
After=network.target

[Service]
Type=forking
LimitNOFILE=65536
ExecStart=/opt/sonatype/nexus/bin/nexus start
ExecStop=/opt/sonatype/nexus/bin/nexus stop
User=nexus
Restart=on-abort
TimeoutSec=600

[Install]
WantedBy=multi-user.target
~~~

| Chỉ thị | Vai trò | Lưu ý |
|---|---|---|
| `Type=forking` | Phù hợp với script `nexus start` đẩy ứng dụng ra background | Không thay thế HTTP readiness |
| `ExecStart` / `ExecStop` | Chỉ định script của đúng bản Nexus | Đường dẫn phải tồn tại và thực thi được |
| `User=nexus` | Chạy với tài khoản riêng | Quyền data/log/blob phải chính xác |
| `LimitNOFILE=65536` | Nâng giới hạn file descriptor trong unit | Đối chiếu cả giới hạn OS/container |
| `Restart=on-abort` | Chính sách restart trong ví dụ của Sonatype | Không tự restart mọi loại lỗi; cần thử trong môi trường thật |
| `TimeoutSec=600` | Thời hạn chờ cho thao tác service | Dữ liệu lớn có thể khởi động chậm |
| `WantedBy=multi-user.target` | Cấu hình để enable lúc boot | Phải gọi `systemctl enable` |

`After=network.target` chỉ là yêu cầu thứ tự từ systemd, **không đảm bảo** remote PostgreSQL, object storage hay mạng bên ngoài đã thực sự truy cập được. Nếu dùng mount/network/DB bên ngoài, thiết kế dependency và readiness tương ứng; không kỳ vọng unit file thay thế health check.

### 4.4. Enable, start và xác minh ở mức service

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable nexus.service
sudo systemctl start nexus.service

systemctl is-enabled nexus.service
systemctl is-active nexus.service
systemctl status nexus.service --no-pager --full
~~~

`enable` cấu hình service tự chạy khi boot nhưng **không tự khởi động ngay**. `start` khởi động ở lần hiện tại nhưng **không tự enable**. Hai mục đích cần kiểm tra riêng.

Khi cần điều tra:

~~~bash
sudo journalctl -u nexus.service -b -n 120 --no-pager
sudo journalctl -u nexus.service -f
~~~

Nếu `start` lỗi trước khi JVM và logger lên, thông tin trong `journalctl` thường hữu ích hơn `nexus.log`. Đọc exit code, lỗi `ExecStart`, danh tính user, thông báo `permission denied` hoặc `No such file`.

## 5. Kiểm tra startup qua log và HTTP

### 5.1. Theo dõi log ứng dụng

Trong ví dụ data directory đã chọn:

~~~bash
sudo tail -n 120 -f /opt/sonatype-work/nexus3/log/nexus.log
sudo tail -n 120 /opt/sonatype-work/nexus3/log/jvm.log
~~~

`nexus.log` chứa các sự kiện startup/shutdown, thông báo và lỗi ứng dụng. `jvm.log` ghi thông tin stdout/stderr hoặc các chẩn đoán JVM. Không lấy một câu log cố định làm tiêu chí readiness vì thông điệp có thể khác giữa các phiên bản. Nếu file log trống, hãy xem journal, quyền tạo thư mục và điều kiện JVM trước tiên.

Kiểm tra cổng trong Linux:

~~~bash
sudo ss -ltnp | grep ':8081'
~~~

Cổng mặc định UI/API là **8081** trong nhiều cài đặt, nhưng có thể thay đổi. Một listener chỉ cho thấy socket đang mở, **không xác nhận** Nexus có thể xử lý request đọc/ghi.

### 5.2. Endpoint readiness chính thức

Sonatype cung cấp hai endpoint quan trọng cho Nexus Repository:

- `GET /service/rest/v1/status`: có thể phục vụ **read** hay chưa.
- `GET /service/rest/v1/status/writable`: có thể phục vụ **read và write** (không ở read-only mode) hay chưa.

Ví dụ chạy **trên chính máy chủ**:

~~~bash
curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status

curl -sS --max-time 10 -o /dev/null -w 'write=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status/writable
~~~

| Kết quả | Cách hiểu |
|---|---|
| **HTTP 200** ở `/status` | Ứng dụng báo sẵn sàng cho read |
| **HTTP 200** ở `/status/writable` | Ứng dụng báo sẵn sàng cho read và write |
| **HTTP 503** | Ứng dụng chưa sẵn sàng cho thao tác tương ứng |
| **`000` của curl** | Không nhận được HTTP response, thường do connection refused, timeout hoặc lỗi mạng/TLS; không phải HTTP status chuẩn |
| **401/403/404/redirect** | Có thể đi sai proxy/base path, gặp ACL hoặc endpoint khác; cần đọc phản hồi và cấu hình |

Trong automation, kiểm tra đồng thời **exit code của curl**, HTTP status và timeout. Đừng dùng `sleep 10` cố định hoặc chờ vô hạn để kết luận khởi động xong. Một lần nhận `200` tại máy chủ cũng chưa xác nhận client bên ngoài có route và credential đúng.

### 5.3. Endpoint kiểm tra trạng thái chi tiết

Ở **Nexus 3.81+**, dùng:

~~~http
GET /service/rest/v1/status/check
~~~

Trước 3.81, endpoint tương ứng là `/service/metrics/healthcheck`. Với endpoint mới, cần quyền quản trị hoặc privilege **`nx-metrics-all`**. Kết quả là tập các check và có thể trả **HTTP 200 ngay cả khi một số check bên trong không healthy**; phải đọc từng trường `healthy` và `message`. Không đưa credential quản trị vào probe công khai.

Các trạng thái mẫu:

| Service | Read status | Writable status | Hành động |
|---|---|---|---|
| inactive/failed | Không kết nối | Không kết nối | Xem journal, script, JVM, quyền |
| active | 503 hoặc timeout | 503 hoặc timeout | Chờ trong giới hạn hoặc điều tra lỗi bootstrap |
| active | 200 | 503 | Có thể phục vụ read; tạm dừng publish và kiểm tra write/read-only |
| active | 200 | 200 | Kiểm tra tiếp repository và phụ thuộc bên ngoài |
| active | 200 | 200, smoke test OK | Có căn cứ công bố ready cho luồng đã thử |

Endpoint status thể hiện trạng thái **nội bộ Nexus**; không thay thế kiểm tra disk, remote database hay external object storage. Cần kết hợp giám sát tài nguyên và smoke test.

### 5.4. Kiểm thử tuyến của CI/CD

Sau khi localhost đạt readiness, gọi endpoint qua HTTPS chính thức:

~~~bash
curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  https://nexus.example.org/service/rest/v1/status
~~~

Nếu localhost trả `200` nhưng HTTPS từ runner thất bại, kiểm tra DNS, TLS/certificate, reverse proxy, firewall, port và load balancer. Nếu endpoint status trả `200` nhưng `mvn deploy` lỗi, điều tra credential, quyền hosted, deployment policy và lưu trữ. Đối với Docker còn phải kiểm tra registry connector, token realm và endpoint theo host/port thực tế.

## 6. Windows: cài và quản lý Windows Service

Trên Windows, các bản Nexus mới có script `bin\install-nexus-service.bat`. Ví dụ (chạy từ Command Prompt có quyền phù hợp, thay đường dẫn thực tế):

~~~bat
cd C:\nexus\bin
install-nexus-service.bat

REM Nếu cần tùy chỉnh data directory theo installer:
REM install-nexus-service.bat C:\my-sonatype-work
~~~

Có thể theo dõi bằng Services Control Panel (`services.msc`) hoặc PowerShell:

~~~powershell
Get-Service -Name SonatypeNexusRepository
Start-Service -Name SonatypeNexusRepository
Get-Service -Name SonatypeNexusRepository

# Dùng curl.exe vì "curl" trên Windows PowerShell cũ có thể là alias.
curl.exe -sS --max-time 10 -o NUL -w "read=%{http_code}\n" http://127.0.0.1:8081/service/rest/v1/status
~~~

Với Windows service hiện đại, Sonatype còn mô tả dạng lệnh của `nexus.exe`:

~~~bat
nexus.exe //ES//SonatypeNexusRepository
nexus.exe //SS//SonatypeNexusRepository
~~~

**Lưu ý theo phiên bản:** hệ lệnh `nexus.exe /start ...`, `/stop ...` thuộc các phiên bản **trước 3.78.0**; hãy dùng installer và lệnh tương ứng của bản hiện tại. Với installer Windows mới, thay đổi `nexus.vmoptions` sau khi service đã được cài có thể **không được nhận chỉ bằng restart**: Sonatype hướng dẫn cài lại service để áp dụng cấu hình.

Khi Windows không start được service:

1. Kiểm tra **Event Viewer** và trạng thái trong `services.msc`.
2. Xác nhận tài khoản Log On của service có quyền đúng trên application/data directory, Java và file log.
3. Xem `<data-dir>\log\nexus.log`, `jvm.log` để biết JVM/ứng dụng có khởi tạo được không.
4. Thử `curl.exe` vào local status, rồi thử HTTPS qua reverse proxy.

Không chạy Nexus từ một terminal khác cùng lúc dùng chung data directory để “bù” cho service đang lỗi.

## 7. Docker và Kubernetes: quản lý vòng đời bằng runtime

Với Docker/Kubernetes, runtime chịu trách nhiệm khởi động lại tiến trình; thường **không cần tạo systemd bên trong container**. Hãy gắn **persistent storage** cho data directory và cấu hình tài nguyên, quyền ghi, backup và health probe thích hợp.

Ví dụ khung Docker cho môi trường lab, chọn image tag/digest đã được kiểm tra trong tổ chức:

~~~bash
docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  -v nexus-data:/nexus-data \
  sonatype/nexus3:YOUR_APPROVED_TAG
~~~

Các lệnh quan sát:

~~~bash
docker ps --filter name=nexus
docker logs --tail 100 nexus
docker inspect --format '{{.State.Status}} {{.RestartCount}}' nexus

curl -sS --max-time 10 -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status
~~~

Container ở trạng thái `running` chưa đủ làm bằng chứng sẵn sàng, tương tự `systemctl active`. Nếu volume mới không có quyền thích hợp, tiến trình có thể khởi chạy rồi chết khi cố tạo dữ liệu hoặc log. Không xóa volume khi xử lý lỗi khởi động.

Trong Kubernetes, phân biệt:

- **startupProbe:** cho phép bootstrap đủ lâu, đặc biệt sau upgrade hoặc khi data lớn.
- **readinessProbe:** loại pod khỏi tuyến lưu lượng khi `/service/rest/v1/status` chưa trả 200; tùy hệ thống cần thêm điều kiện write.
- **livenessProbe:** đánh giá tình trạng tiến trình bị treo; tránh thiết kế quá gắt khiến downtime database tạm thời gây vòng lặp restart.

Mẫu probe cơ bản, giả sử HTTP trên 8081:

~~~yaml
startupProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
~~~

Giá trị delay/timeout là **ví dụ**, cần đo thời gian khởi động thực tế và chỉnh theo phiên bản, dung lượng dữ liệu, database và profile tải. Với cụm HA, giám sát riêng từng node, database và load balancer.

## 8. Tìm đúng log và nguyên nhân khởi động thất bại

Sonatype lưu log trong `<data-dir>/log/`:

| Nguồn | Dữ liệu chính | Khi cần xem |
|---|---|---|
| `journalctl -u nexus.service` | Lỗi unit, exit code, lịch sử start/stop/restart | Service không start hoặc restart liên tục |
| `nexus.log` | Startup, shutdown, lỗi và warning của ứng dụng | Tiến trình đã chạy nhưng chưa ready |
| `jvm.log` | Stdout/stderr JVM và thông tin phục vụ chẩn đoán JVM | Nghi JVM, heap, crash hoặc lỗi runtime |
| `request.log` | HTTP request vào Nexus, mã phản hồi, thời gian xử lý | UI/API có phản hồi nhưng client báo lỗi |
| `outbound-request.log` | HTTP ra upstream (ở bản hỗ trợ) | Proxy Maven/npm/Docker gặp lỗi từ upstream |
| Windows Event Viewer / `docker logs` / `kubectl logs` | Tiến trình theo nền tảng | Windows service/container thất bại |

~~~mermaid
flowchart TD
  S{"Nexus khởi động được?"}
  S -->|Không| J["Service journal / Event Viewer / docker logs"]
  J --> K["Script, user, file permission, JVM, memory"]
  S -->|Có| R{"GET /status = 200?"}
  R -->|Không| L["nexus.log và jvm.log; kiểm tra bootstrap, DB, storage"]
  R -->|Có| W{"GET /status/writable = 200?"}
  W -->|Không| O["Kiểm tra read-only, database, disk/volume"]
  W -->|Có| A["Smoke test Maven/npm/Docker"]
  A --> B{"Luồng artifact đạt?"}
  B -->|Không| C["request.log, repo config, auth, cache, Docker connector"]
  B -->|Có| D["Sẵn sàng cho luồng đã xác minh"]
~~~

### 8.1. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân cần xét | Kiểm tra phù hợp |
|---|---|---|
| `systemctl start` lỗi ngay, không có `nexus.log` mới | Sai `ExecStart`, script không có quyền, user sai, Java không chạy | `systemctl status`, `journalctl`, kiểm tra đường dẫn thực |
| Service restart liên tục | JVM crash, thiếu RAM, lỗi storage hoặc cấu hình, restart policy | Xem exit code, `nexus.log`, `jvm.log`, kernel/container OOM log |
| Process active nhưng status 503 | Bootstrap chưa xong hoặc dịch vụ nội bộ lỗi | Theo dõi log theo mốc thời gian, xác nhận timeout hợp lý |
| Read 200, write 503 | Read-only mode hoặc chưa sẵn sàng phục vụ ghi | Kiểm tra application state, database và dung lượng |
| Status `000` / connection refused | Sai host/port, chưa có listener, firewall hoặc service đã dừng | `ss -ltnp`, cấu hình HTTP, proxy log |
| Báo `Address already in use` | Cổng bị tiến trình khác chiếm | Xác định PID/owner, xử lý xung đột có kiểm soát |
| `Permission denied` tại data/log | Service user, ACL hoặc volume mount sai | Kiểm tra user thực tế và quyền trên đường dẫn cần ghi |
| `Too many open files` | Giới hạn file descriptor thấp | Kiểm tra `LimitNOFILE` và OS limits |
| Sai Java runtime | Dùng JDK ngoài không tương thích hoặc override trỏ nhầm | Kiểm tra bản phân phối/JVM và compatibility matrix |
| PostgreSQL hoặc blob store unavailable | DNS/network/TLS/credential/mount ngoài | Kiểm tra kết nối và health dependency từ host/container |
| UI lên nhưng Maven/npm/Docker còn lỗi | Repo không đúng, quyền, upstream, cache, connector | Đối chiếu endpoint và `request.log` |
| Publish thất bại, read vẫn thành công | Hosted quyền ghi, immutable version, read-only hoặc disk | `/status/writable`, role, deployment policy, free space |

**Lỗi dễ gặp khi theo hướng dẫn cũ:** file PID có dạng `i4jdaemon_...` thuộc hướng dẫn Sonatype cho các bản **tới 3.77.2**. Từ **3.78.0** cơ chế đã thay đổi. Không xóa “PID file cũ” theo công thức lấy từ blog cũ nếu chưa xác nhận phiên bản và chắc chắn không có tiến trình hoạt động.

### 8.2. Tình huống: status read thành công nhưng Maven deploy thất bại

Giả sử sau reboot:

- `systemctl is-active nexus` → `active`.
- `GET /status` → 200.
- `GET /status/writable` → 503.
- Pipeline `mvn deploy` vào `maven-releases` lỗi.

Cần điều tra **tình trạng writable trước khi nghi Maven sai password**. Kiểm tra read-only mode, log ứng dụng, database, blob store và dung lượng. Khi writable trả 200, thử publish vào **hosted lab** bằng account có quyền tối thiểu. Nếu lab thành công mà release thực vẫn lỗi, chuyển sang kiểm tra `distributionManagement`, quyền publisher, version đã tồn tại và chính sách cấm redeploy trên repository đích.

Một tình huống khác: status local 200 nhưng CI không thể tải npm package qua `https://nexus.example.org/repository/npm-all/`. Lúc này ưu tiên quan sát reverse proxy/TLS/route, registry theo scope, credential của runner, cache và kết nối upstream. Không khởi động lại Nexus chỉ vì một registry endpoint lỗi.

## 9. Restart và kiểm chứng sau bảo trì

Khi Nexus là điểm tập trung cho CI/CD, restart có thể cắt ngang upload Docker layer, triển khai Maven, tải npm tarball hoặc task nền. Quy trình bảo trì nên có:

1. Xác định cửa sổ bảo trì, giảm hoặc dừng job publish đang diễn ra; với HA thì drain node theo cách phù hợp.
2. Ghi lại trạng thái trước thay đổi: phiên bản, status read/write, disk space, health database/volume và log.
3. Xác minh backup/restore, đặc biệt sự nhất quán giữa database, blob store và cấu hình.
4. Dừng bằng service manager: `sudo systemctl stop nexus.service` hoặc API/runtime tương ứng; theo dõi hoàn tất. Tránh `kill -9` như thao tác thường xuyên.
5. Khởi động lại, theo dõi service journal và `nexus.log`, kiểm tra readiness.
6. Thử tải dependency qua proxy/group và publish mẫu vào hosted riêng (khi yêu cầu). Chỉ khôi phục pipeline ghi khi điều kiện thực tế đạt.
7. Ghi nhận nguyên nhân/khác biệt, xác nhận tự khởi động sau reboot trong môi trường thử nghiệm thích hợp.

Ví dụ:

~~~bash
sudo systemctl restart nexus.service
systemctl status nexus.service --no-pager
sudo journalctl -u nexus.service -b -n 80 --no-pager

curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status
curl -sS --max-time 10 -o /dev/null -w 'write=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status/writable
~~~

Trong môi trường tự động hóa, dùng vòng poll **có timeout, kết quả thất bại rõ ràng và giãn cách hợp lý** để chờ readiness. Không suy rằng chỉ cần process tồn tại trong 10 giây là hệ thống đã sẵn sàng phát hành artifact.

## 10. Bài thực hành: chứng minh quá trình khởi động

**Môi trường:** máy lab với Nexus Repository 3 chạy dưới systemd hoặc Docker, có ít nhất một repository dùng để kiểm thử. Không restart máy production ngoài cửa sổ bảo trì.

### Bài A — Đo các mốc startup

1. Xác minh service và user: `systemctl cat nexus.service`, `id nexus`, đường dẫn ứng dụng/data.
2. Sau lệnh start hoặc restart có kiểm soát, ghi lại thời điểm `systemctl is-active` thành `active`.
3. Đọc `journalctl` và `nexus.log` để tìm diễn biến bootstrap.
4. Quan sát cổng HTTP và gọi `/status`, `/status/writable`.
5. Ghi các mốc vào bảng:

| Mốc | Thời gian hoặc độ trễ | Bằng chứng |
|---|---|---|
| Service manager nhận start | ... | journal/systemctl |
| JVM/process hiện diện | ... | PID/status |
| HTTP listener mở | ... | ss/netstat |
| Readiness read 200 | ... | curl /status |
| Writable 200 | ... | curl /status/writable |
| Client tải package thành công | ... | Maven/npm/Docker + request log |

**Câu hỏi:** Nếu service active từ giây thứ 5 nhưng HTTP ready sau giây thứ 80, health probe nào phù hợp để tránh đưa yêu cầu CI/CD vào quá sớm?

### Bài B — Mô phỏng lỗi dễ phục hồi

- Dùng **cổng giả định không lắng nghe** trong lệnh curl của lab (ví dụ 18081) để quan sát `000/Connection refused`. Không chỉnh port chính của Nexus.
- Thử `/status/check` trên bản Nexus hỗ trợ với danh tính không đủ quyền, rồi đối chiếu với tài khoản được cấp privilege phù hợp. Không ghi credential vào script công khai.
- Từ một tài khoản chỉ được đọc, thử ghi vào **hosted lab** để thấy lỗi phân quyền khác lỗi khởi động. Không đổi role hoặc deploy lại release production.
- Đặt lại cấu hình bài thử rồi xác minh read/write và log lần cuối.

### Điều kiện hoàn thành

Bài lab **PASS** khi có bằng chứng rằng service tự khởi động theo OS/runtime, ứng dụng trả đúng trạng thái read/write, log hỗ trợ xác định điểm lỗi, và ít nhất một luồng artifact thực tế hoạt động qua repository phù hợp. Nếu chỉ có ảnh chụp `systemctl active` thì **chưa đủ**.

## 11. Các sai lầm cần tránh

1. **“Service active nghĩa là Nexus ready.”** Cần kiểm tra HTTP readiness và thử repository.
2. **“Trả HTTP 200 ở trang chủ nghĩa là mọi registry đều khỏe.”** Maven, npm, Docker có credential/route/connector riêng.
3. **“Nexus luôn cần Java hệ thống.”** Bản phân phối chính thức gần đây có bundled Java 21; kiểm tra phiên bản.
4. **“Mọi Nexus đều có sẵn nexus.rc.”** Từ 3.80 phải tự tạo nếu muốn dùng file này.
5. **“Status/check trả 200 là mọi check healthy.”** Phải đọc nội dung và xác thực phù hợp.
6. **“Restart service sẽ giải quyết mọi lỗi publish.”** Nếu read/write healthy mà upload vẫn lỗi, cần kiểm tra hosted repository, quyền, policy và storage.
7. **“Xóa cache, lock, PID hoặc data để startup nhanh hơn.”** Thao tác này có thể làm mất dữ liệu; chỉ thực hiện sau khi xác định đúng phiên bản và nguyên nhân.
8. **“Container running là dữ liệu đã an toàn.”** Cần persistent volume, backup và khả năng restore đã được kiểm chứng.

## Tài liệu tham khảo chính thức

- [Sonatype: Run as a Service](https://help.sonatype.com/en/run-as-a-service.html) — unit systemd, `nexus.rc`, Windows và thay đổi về PID.
- [Sonatype: Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) — script startup, Windows service và post-install.
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html) — `status`, `status/writable` và `status/check`.
- [Sonatype Support: System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository) — diễn giải HTTP và quyền của status checks.
- [Sonatype: Logging](https://help.sonatype.com/en/logging.html) — `nexus.log`, `jvm.log`, `request.log`.
- [Sonatype: System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — Java runtime, tài nguyên, OS và giới hạn file.
- [Sonatype: Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — thay đổi runtime, database và hướng nâng cấp.

*Tất cả đường dẫn, tên service, port, tag và ngưỡng probe trong ví dụ cần được đối chiếu với phiên bản, edition, hệ điều hành và cách triển khai thực tế; bài viết tập trung vào quản lý tiến trình và xác minh trạng thái khởi động của Nexus Repository.*
