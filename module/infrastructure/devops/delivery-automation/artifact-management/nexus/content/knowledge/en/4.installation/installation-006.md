# Chạy bằng tài khoản hệ thống có quyền phù hợp

> **Chương:** Cài đặt. **Phạm vi:** Sonatype Nexus Repository 3 trong chuỗi build/phát hành artifact. Bài này tập trung vào tài khoản hệ điều hành chạy tiến trình Nexus, quyền truy cập tệp và cách cấu hình dịch vụ trên Linux, Docker/Kubernetes và Windows. Ví dụ đường dẫn được dùng để minh họa; cần đối chiếu với bản Nexus và phương án cài đặt thực tế.

## 1. Vì sao tài khoản chạy Nexus là một quyết định bảo mật và vận hành?

Sonatype Nexus Repository thường nằm giữa các hệ thống CI/CD và kho thư viện bên ngoài: nhận bản phát hành nội bộ qua hosted repository, cache phụ thuộc qua proxy repository và phục vụ nhiều nhóm qua group repository. Vì vậy tiến trình Nexus có quyền truy cập vào **artifact, metadata, dữ liệu cấu hình, thông tin xác thực upstream, log và đôi khi cả dữ liệu nhạy cảm của doanh nghiệp**.

Nếu khởi chạy Nexus dưới tài khoản `root` trên Linux hoặc `LocalSystem` với quyền quá rộng trên Windows, một lỗ hổng ở ứng dụng hoặc thao tác nhầm có thể ảnh hưởng đến nhiều tài nguyên của máy chủ. Nếu quyền hạn quá chặt hoặc quyền sở hữu thư mục không nhất quán, Nexus lại không thể tạo log, tải artifact, cập nhật metadata hoặc khởi động. Mục tiêu là dùng **một service account chuyên dụng với đủ quyền để Nexus hoạt động nhưng không có quyền quản trị hệ điều hành không cần thiết**.

Sonatype khuyến nghị dùng tài khoản OS chuyên dụng và **không chạy Nexus Repository dưới `root`**. Đối với cách cài từ archive trên Linux, tài khoản chạy Nexus cũng phải dùng được **một shell hợp lệ**; không nên mặc định chọn `/usr/sbin/nologin` cho trường hợp dùng launcher của Nexus nếu chưa xác minh khả năng tương thích. Có thể khóa đăng nhập bằng mật khẩu, hạn chế SSH và không cấp sudo mà vẫn giữ shell cần thiết cho launcher.

### Ba loại danh tính không được nhầm lẫn

| Danh tính | Ví dụ | Có quyền làm gì? |
| --- | --- | --- |
| **OS service account** | Linux user `nexus`, Windows `svc-nexus`, container UID `200` | Chạy tiến trình Java, đọc/ghi thư mục Nexus và truy cập mạng theo quyền hệ thống |
| **Nexus application user/role** | `admin`, `ci-publisher`, `ci-reader` | Đăng nhập giao diện/API, upload Maven/npm/Docker, đọc repository theo role trong Nexus |
| **CI/CD hoặc dịch vụ bên ngoài** | GitLab Runner, Jenkins, PostgreSQL account, upstream credential | Kết nối đến Nexus hoặc cơ sở dữ liệu bằng danh tính và quyền riêng |

Ví dụ, `ci-publisher` có quyền deploy vào `maven-releases` **không cần** là tài khoản Linux chạy Nexus. Tương tự, đổi OS user từ `root` sang `nexus` **không tự sửa** cấu hình RBAC bên trong Nexus. Phân quyền phải đúng ở từng lớp.

## 2. Ma trận quyền tối thiểu cần thiết

Xét cài đặt archive trên Linux với hai đường dẫn minh họa:

- **Thư mục cài đặt** `$install-dir`: `/opt/sonatype/nexus` (có thể là symlink đến thư mục theo phiên bản), chứa `bin/nexus`, `bin/nexus.vmoptions`, cấu hình và chương trình.
- **Thư mục dữ liệu** `$data-dir`: `/opt/sonatype-work/nexus3`, chứa dữ liệu ứng dụng và thường gồm `log/`, `tmp/`, blob store, cấu hình và mật khẩu admin khởi tạo. Vị trí thật có thể khác, phải tra cấu hình runtime trước khi cấp quyền.

| Đối tượng | Quyền cho OS user `nexus` | Ghi chú |
| --- | --- | --- |
| Thư mục cài đặt và launcher | Đủ quyền đọc, thực thi và ghi nơi phiên bản/launcher yêu cầu | Tài liệu Sonatype yêu cầu service account có quyền đọc/ghi vào `$install-dir`; chỉ cấp trên đúng cây cài đặt |
| `$data-dir` và các thư mục con | Đọc/ghi/tạo/xóa trong phạm vi dữ liệu Nexus | Quan trọng với database nhúng, blob store, metadata, cấu hình, logs và task |
| `$data-dir/log` và `$data-dir/tmp` | Tạo/ghi file, truy cập thư mục | JVM dùng `tmp` để giải nén hoặc nạp tệp; tránh mount `noexec` cho vị trí `java.io.tmpdir` |
| Thư mục cha | Quyền **traverse** (`x` trên Linux) đến thư mục đích | Quyền `rw` ở file không đủ nếu không thể đi qua một thư mục cha |
| Truststore/chứng chỉ/secret cần dùng | Đọc đúng file; chỉ ghi khi quy trình yêu cầu | Không để `admin.password`, khóa riêng TLS hoặc token ở chế độ đọc công khai |
| Cổng dịch vụ và mạng | Kết nối cổng ứng dụng và các đích outbound được phép | Dùng cổng không đặc quyền như `8081`; đưa TLS/443 ra reverse proxy hoặc load balancer |
| Database ngoài, object storage | Dùng credential chuyên biệt theo nhu cầu | Tách quyền OS khỏi quyền PostgreSQL và bucket; không dùng tài khoản quản trị toàn hệ thống |
| Công cụ quản trị OS | **Không cần** sudo, quyền root hoặc quyền ghi lên mọi thư mục | Hạn chế phạm vi ảnh hưởng khi xảy ra lỗi hoặc bị khai thác |

**Không dùng `chmod -R 777` để chữa lỗi truy cập.** Cách này cấp quyền quá rộng và che giấu nguyên nhân thực sự như sai owner, thiếu quyền trên thư mục cha, SELinux, ACL hay mount không phù hợp.

## 3. Thực hành Linux: tạo tài khoản và chuẩn bị thư mục

### 3.1. Giả định trước khi làm

Trong ví dụ này, quản trị viên đã tải và giải nén một bản Nexus Repository 3 được hỗ trợ, đường dẫn `/opt/sonatype/nexus` trỏ đến bản cài đặt thực, và dữ liệu sẽ nằm ở `/opt/sonatype-work/nexus3`. Thao tác tạo user, đổi ownership và cài `systemd` cần quyền quản trị **khi thiết lập**; sau khi hoàn tất, **tiến trình Nexus** phải chạy dưới `nexus`.

Đối với hệ thống đang chạy, **dừng Nexus, xác minh đường dẫn và có bản sao lưu nhất quán trước khi thay đổi ownership**. Không áp dụng đệ quy trên `/opt` hoặc `/opt/sonatype` nếu trong đó có những ứng dụng khác.

Tạo tài khoản theo cách tương thích với nhiều bản phân phối Linux dùng `useradd`:

```bash
sudo groupadd --system nexus
sudo useradd --system --gid nexus \
  --home-dir /home/nexus --create-home --shell /bin/bash nexus
sudo passwd --lock nexus

id nexus
getent passwd nexus
```

Các lệnh tạo tài khoản chỉ chạy **một lần**; nếu user/group đã có, phải kiểm tra UID/GID và các quyền hiện hữu thay vì tạo trùng. `passwd --lock` vô hiệu hóa đăng nhập bằng mật khẩu, nhưng không thay thế cấu hình chặn đăng nhập SSH bằng key theo chính sách doanh nghiệp. Không thêm `nexus` vào nhóm `sudo`/`wheel`.

### 3.2. Xác minh đường dẫn trước khi đổi quyền

Với cài đặt từ archive, bản thân `/opt/sonatype/nexus` thường là symlink. `chown -R` vào một symlink có thể không cho kết quả như mong đợi, nên lấy **đường dẫn thật** rồi kiểm tra:

```bash
NEXUS_INSTALL_REAL="$(readlink -f /opt/sonatype/nexus)"
NEXUS_DATA_DIR=/opt/sonatype-work/nexus3

printf 'Install: %s\nData: %s\n' "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
test -n "$NEXUS_INSTALL_REAL"
test -f "$NEXUS_INSTALL_REAL/bin/nexus"
test -d "$NEXUS_INSTALL_REAL/etc"
```

**Điều kiện bắt buộc trước bước tiếp theo:** ba lệnh `test` phải thành công và đường dẫn thật phải nằm trong thư mục cài đặt Nexus đã được quản trị viên xác nhận. Nếu một điều kiện sai, dừng ở đây để kiểm tra cấu trúc thư mục. Với data path, xem `-Dkaraf.data` và `-Djava.io.tmpdir` trong `bin/nexus.vmoptions` hoặc cấu hình runtime tương ứng của bản đang dùng; không giả định dữ liệu lúc nào cũng ở vị trí ví dụ.

### 3.3. Cấp đúng quyền trên đúng cây thư mục

Sau khi chắc chắn Nexus đã dừng, các đường dẫn không trỏ nhầm và không chứa dữ liệu dùng chung của dịch vụ khác:

```bash
sudo install -d -o nexus -g nexus -m 0750 "$NEXUS_DATA_DIR"

# Chỉ áp dụng cho cây cài đặt THẬT và cây dữ liệu Nexus đã xác minh.
sudo chown -R nexus:nexus "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
sudo chmod 0750 "$NEXUS_DATA_DIR"

# Kiểm tra quyền trên đường dẫn và các thư mục cha.
namei -l "$NEXUS_INSTALL_REAL/bin/nexus"
namei -l "$NEXUS_DATA_DIR"
ls -ld "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
```

`chown` chỉ thay đổi owner/group; **không tự tạo quyền thực thi** trên launcher nếu file bị mất bit `x`. Duy trì quyền đọc/thi hành cần thiết của bản phân phối, chỉ điều chỉnh các file thực sự gặp vấn đề. Nếu `NEXUS_DATA_DIR` nằm trên NFS, object-backed filesystem hoặc volume đặc biệt, phải đánh giá UID/GID, ACL, `root_squash` và hỗ trợ filesystem thay vì chỉ chown theo thói quen.

Thử các quyền cơ bản bằng chính account sẽ chạy Nexus:

```bash
sudo -u nexus /bin/bash -c \
  'test -r /opt/sonatype/nexus/bin/nexus && \
   test -x /opt/sonatype/nexus/bin/nexus && \
   test -w /opt/sonatype-work/nexus3 && \
   echo "OK: launcher va data dir co quyen phu hop"'
```

Nếu lệnh trên thất bại, kiểm tra quyền thư mục cha, đường dẫn symlink và user/group thực tế. Không cần chạy toàn bộ Nexus dưới `sudo` để thử khả năng ghi.

## 4. Cấu hình Nexus như dịch vụ `systemd`

Nexus nên chạy dưới service manager để tự khởi động sau khi máy chủ reboot và để đội vận hành theo dõi trạng thái. Với cài đặt archive trên Linux, Sonatype mô tả cách dùng `systemd` và `bin/nexus`.

### 4.1. Cấu hình `nexus.rc` và nhận diện phiên bản

Trong `bin/nexus.rc`, có thể ghi rõ:

```bash
run_as_user="nexus"
```

Từ **Nexus Repository 3.80 trở lên**, file `nexus.rc` **không còn được đóng gói sẵn**; nếu cần dùng cấu hình này, hãy tạo file trong `bin/`. Ví dụ chạy với `systemd` bên dưới cũng có `User=nexus`; đây là thuộc tính quyết định OS user khi `systemd` khởi chạy tiến trình. Không thay đổi account ở một nơi mà bỏ quên cấu hình đang có ở nơi khác. Nếu cài qua Docker image, dùng cơ chế user/UID của container thay vì chỉnh `nexus.rc` trên host.

### 4.2. File dịch vụ

Tạo `/etc/systemd/system/nexus.service` với nội dung mẫu sau; chỉ làm sau khi xác nhận đường dẫn `ExecStart`/`ExecStop` tồn tại:

```ini
[Unit]
Description=Sonatype Nexus Repository
Wants=network-online.target
After=network-online.target

[Service]
Type=forking
User=nexus
Group=nexus
LimitNOFILE=65536
ExecStart=/opt/sonatype/nexus/bin/nexus start
ExecStop=/opt/sonatype/nexus/bin/nexus stop
Restart=on-abort
TimeoutSec=600
UMask=0027

[Install]
WantedBy=multi-user.target
```

Ở đây `User` và `Group` cố định danh tính tiến trình, `LimitNOFILE` tăng giới hạn file descriptor (Nexus cần mở nhiều file/socket), `UMask` hạn chế quyền mặc định của file mới, `TimeoutSec` cho ứng dụng thời gian khởi động/dừng. `Restart=on-abort` là một lựa chọn theo ví dụ chính thức; nếu muốn đổi sang chính sách tự khởi động lại mạnh hơn, phải thử cách ứng dụng xử lý shutdown và sự cố lưu trữ. `systemd` có cấu hình sandboxing bổ sung, nhưng chỉ kích hoạt từng thuộc tính sau khi kiểm tra ảnh hưởng đến thư mục ghi và runtime của Nexus.

Kích hoạt dịch vụ:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now nexus.service
sudo systemctl status nexus.service --no-pager
```

Đối với cài mới, khởi động có thể mất một khoảng thời gian để tạo dữ liệu ban đầu. Tránh quyết định “khởi động thất bại” chỉ vì HTTP chưa sẵn sàng trong vài giây. Kiểm tra log và trạng thái hệ thống để xác nhận ứng dụng đã nhận request.

### 4.3. Kiểm chứng Nexus thực sự chạy dưới user đúng

Không dừng ở kết quả `systemctl active`; cần đối chiếu **cấu hình dịch vụ**, **danh tính process đang chạy** và **quyền thực tế khi đọc/ghi**:

```bash
systemctl show nexus.service -p User -p Group -p MainPID
sudo systemctl status nexus.service --no-pager

# Dùng PID lấy từ MainPID hoặc tìm process Java thuộc Nexus.
ps -eo user,group,pid,comm | grep -E '(^USER|java|nexus)'

# Log trong data dir minh họa; dùng đường dẫn thực tế của hệ thống.
sudo journalctl -u nexus.service -n 80 --no-pager
sudo tail -n 80 /opt/sonatype-work/nexus3/log/nexus.log

# Kiểm tra HTTP cục bộ; giá trị HTTP 200/3xx chỉ chứng minh endpoint phản hồi.
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/
```

Trong `ps`, tiến trình Java chịu trách nhiệm Nexus cần thuộc user `nexus`, không phải `root`. `User=nexus` trong unit là dấu hiệu cấu hình, nhưng **quan sát process thật** mới chứng minh dịch vụ đang chạy như mong đợi. Nếu host có nhiều JVM, xác định đúng PID Nexus trước khi kết luận. Quyền hệ điều hành và tính sẵn sàng HTTP phải được kiểm tra riêng: nhận mã HTTP là một bước, kiểm tra được upload/download artifact Maven/npm/Docker theo role mới chứng minh luồng phân phối hoạt động.

## 5. Lưu ý đặc biệt về thư mục dữ liệu, log và `tmp`

Đường dẫn dữ liệu quyết định phần lớn lỗi quyền. Dưới đây là các thư mục hay gặp trong `$data-dir`:

| Đường dẫn tương đối | Vai trò | Dấu hiệu sai quyền |
| --- | --- | --- |
| `log/` | `nexus.log`, `request.log` và log ứng dụng | Không tạo/rotate log; không thấy lỗi chi tiết khi khởi động |
| `tmp/` | File tạm, tải xuống, xử lý tệp, thư viện native | Lỗi tạo file tạm, `UnsatisfiedLinkError` nếu mount có `noexec` |
| `blobs/` hoặc blob store cấu hình riêng | Nội dung artifact nhị phân | Upload/download thất bại, lỗi thao tác với blob |
| `db/` và các vùng dữ liệu/metadata tùy bản | Trạng thái repository, index và cấu hình lưu trữ | Nexus không mở được dữ liệu, lỗi lock, database hoặc ghi metadata |
| `admin.password` (lúc khởi tạo) | Mật khẩu quản trị ban đầu | Không đọc được để hoàn tất thiết lập; rò rỉ nếu cấp quyền quá rộng |

Tên và vị trí thư mục có thể thay đổi theo loại database/blob store và phiên bản Nexus. Với PostgreSQL ngoài, quyền truy cập database được kiểm soát bằng account PostgreSQL riêng; OS user `nexus` không cần quyền admin PostgreSQL. Nếu blob store ở S3 hoặc dịch vụ ngoài, cần tách credential/cloud role tương ứng khỏi quyền thư mục cục bộ.

**Cảnh báo về `tmp`:** Sonatype nêu rõ phân vùng chứa thư mục Java temp không được bật mount option `noexec`, vì Nexus có thể cần ánh xạ/thực thi thư viện native trong quá trình khởi động. Có thể kiểm tra:

```bash
findmnt -T /opt/sonatype-work/nexus3/tmp -o TARGET,OPTIONS
df -h /opt/sonatype-work/nexus3
```

Nếu chưa có `tmp`, xác minh đường dẫn `-Djava.io.tmpdir` thực tế và tạo thư mục dưới đúng data dir với owner phù hợp **trước khi** kiểm tra mount. Đừng xóa nội dung `tmp` khi tiến trình đang chạy để chữa lỗi quyền một cách tùy tiện. Sonatype cũng yêu cầu còn đủ dung lượng trống tại vùng temp; thiếu dung lượng có thể biểu hiện tương tự lỗi permission.

## 6. Chạy bằng user không đặc quyền trong Docker và Kubernetes

### 6.1. Docker: UID trong image phải ghi được `/nexus-data`

Docker image chính thức `sonatype/nexus3` dùng `/nexus-data` để lưu dữ liệu bền vững và **chạy tiến trình dưới UID 200** theo hướng dẫn Sonatype. Cần duy trì một volume bền vững; nếu container mất đi mà dữ liệu chỉ nằm ở lớp ghi tạm của container, repository có nguy cơ mất dữ liệu.

Ví dụ với **named volume** (thay tag phiên bản bằng bản chính thức đã xác minh, không dùng `latest` cho production):

```bash
docker volume create nexus-data

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 127.0.0.1:8081:8081 \
  -v nexus-data:/nexus-data \
  sonatype/nexus3:3.98.3

docker exec nexus id
docker exec nexus ls -ld /nexus-data
docker logs --tail 100 nexus
```

Image tag `3.98.3` chỉ là ví dụ tại thời điểm viết; kiểm tra sự tồn tại của tag, tính tương thích và chính sách vá lỗi trước khi dùng. Lệnh publish port chỉ trên loopback để minh họa việc đặt Nexus sau một reverse proxy/TLS gateway; nếu không có proxy, client từ máy khác sẽ không thể kết nối trực tiếp.

Với **bind mount** từ host, quyền của thư mục host cần khớp UID/GID mà container sử dụng, có thể tạo trước như sau khi đã xác minh đường dẫn:

```bash
sudo install -d -o 200 -g 200 -m 0750 /srv/nexus-data

# Chỉ dùng nếu đã chuẩn bị host path và policy SELinux phù hợp.
docker run -d --name nexus \
  -p 127.0.0.1:8081:8081 \
  -v /srv/nexus-data:/nexus-data \
  sonatype/nexus3:3.98.3
```

Trên host bật SELinux, có thể cần nhãn volume phù hợp (chẳng hạn tùy chọn `:Z` của Docker với private bind mount) bên cạnh quyền Unix. `chown` thư mục sai hoặc tắt SELinux bừa bãi không phải hướng khắc phục có kiểm soát. UID của image khác với user có tên `nexus` trên host: **kernel kiểm tra UID/GID số** khi truy cập bind mount.

Hai ví dụ `docker run` là **hai lựa chọn thay thế nhau**: chỉ chạy một container tên `nexus` với loại volume đã chọn, không chạy liên tiếp cả hai ví dụ khi container đầu vẫn tồn tại.

### 6.2. Kubernetes: `runAsUser`, `fsGroup` và PVC

Với image chính thức có UID 200, một đoạn cấu hình Pod mẫu:

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    fsGroup: 200
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: nexus
      image: sonatype/nexus3:3.98.3
      securityContext:
        runAsNonRoot: true
        runAsUser: 200
        runAsGroup: 200
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      ports:
        - containerPort: 8081
      volumeMounts:
        - name: nexus-data
          mountPath: /nexus-data
  volumes:
    - name: nexus-data
      persistentVolumeClaim:
        claimName: nexus-pvc
```

Đây là **đoạn Pod spec minh họa**, không phải manifest triển khai hoàn chỉnh: thực tế phải thêm `apiVersion`, `kind`, `metadata`, tài nguyên, probes, network, PVC và cấu hình cụ thể. `runAsUser` xác định UID tiến trình; `fsGroup` có thể hỗ trợ cấp quyền theo nhóm trên volume. Hiệu quả phụ thuộc CSI driver, storage class, NFS/ACL và cơ chế `fsGroup` của cluster; có môi trường cần chuẩn bị quyền trước cho volume hoặc dùng quy trình init phù hợp. Không mặc định tạo `initContainer` chạy root chỉ để sửa quyền mà chưa kiểm tra khả năng chuẩn bị PVC từ nền tảng lưu trữ.

**Kubernetes ServiceAccount** là danh tính truy cập Kubernetes API, khác với **Linux UID của tiến trình**. Nếu Nexus không cần gọi Kubernetes API, tắt tự mount token là một cách giảm quyền không cần thiết. Với triển khai HA, phải theo kiến trúc và edition được Sonatype hỗ trợ; **không** tự tăng `replicas: 2` dùng chung một volume để coi là HA.

## 7. Trên Windows: dịch vụ chạy bằng tài khoản riêng

Khi cài Nexus Repository 3 trên Windows, script và service launcher khác Linux. Sonatype cung cấp `bin\install-nexus-service.bat` cho các bản hiện hành và cho phép quản lý dịch vụ qua Windows Services. Tài khoản thực thi nên là một **local service account chuyên dụng hoặc domain service account/gMSA thích hợp** theo chính sách của tổ chức; tránh dùng tài khoản Domain Admin hay LocalSystem nếu không có yêu cầu bắt buộc.

Quy trình khái quát:

1. Cài service theo đúng hướng dẫn **Run as a Service** ứng với version đang chạy.
2. Trong **Services → Properties → Log On**, cấu hình tài khoản dịch vụ và cấp quyền **Log on as a service** nếu chính sách máy/domain yêu cầu.
3. Cấp quyền **Read/Execute** và phần quyền **Modify/Write** cần thiết trên đường dẫn cài Nexus và data dir theo hướng dẫn Sonatype; tránh cấp Modify trên toàn bộ ổ đĩa.
4. Kiểm tra ACL của thư mục cha, file cấu hình, chứng chỉ, log và thư mục temp; khởi động lại service để kiểm chứng danh tính thực tế.
5. Đối với các bản Windows service hiện hành, nếu thay đổi `nexus.vmoptions` sau khi cài service, đọc tài liệu Sonatype vì có trường hợp **phải cài lại service** để cấu hình mới được nhận.

Có thể dùng **Task Manager → Details** hoặc Process Explorer với cột *User name* để xác nhận process Nexus chạy bằng đúng account; dùng Event Viewer và `nexus.log` để phân tích lỗi service. Tránh đưa mật khẩu service account vào lệnh shell, lịch sử PowerShell hoặc tệp văn bản không được bảo vệ.

## 8. Xử lý sự cố khi đổi từ `root` sang service account

Đổi owner trên một hệ thống đã từng chạy bằng `root` có thể để lộ những file bị tạo dưới UID cũ. Khi lỗi xảy ra, kiểm tra **đường dẫn chính xác trong thông báo lỗi**, UID/GID và quyền thực tế trước khi thay đổi hàng loạt.

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và hướng xử lý |
| --- | --- | --- |
| Nexus không tạo log hoặc không khởi động | `$data-dir` hoặc thư mục cha do `root` sở hữu; thiếu quyền traverse | Kiểm tra `namei -l`, `ls -ld` và `journalctl`; dừng service, sửa owner/chế độ quyền **đúng cây Nexus** |
| `Permission denied` khi ghi blob/upload Maven/npm/Docker | Blob store trên mount khác, UID/GID/ACL không khớp | Kiểm tra location blob store, mount/ACL/SELinux; thử quyền bằng chính UID đang chạy |
| `java.lang.UnsatisfiedLinkError ... Operation not permitted` | Mount chứa Java tmp có `noexec` | Tra `-Djava.io.tmpdir`, chạy `findmnt -T`, chuyển sang cấu hình mount phù hợp theo chính sách |
| `systemd` báo start lỗi hoặc chạy với user không mong muốn | Unit sai `User=`, launcher path sai, `nexus.rc` không nhất quán | `systemctl cat nexus`; `systemctl show -p User -p Group -p MainPID`; kiểm tra chính xác bản launcher |
| Docker/container báo không ghi được `/nexus-data` | Bind mount owner không khớp UID 200; PVC driver xử lý `fsGroup` khác mong đợi | `docker exec nexus id`, kiểm tra owner bên host/volume, đối chiếu policy SELinux/CSI |
| Sau nâng cấp, quyền mất hoặc Nexus không thể ghi file mới | Deploy bằng user khác, thay đường dẫn symlink hoặc giải nén file với owner mới | Dừng service, xác định install path **mới** và data dir hiện hành; cấp quyền có kiểm soát, kiểm tra lại |
| HTTP trả `401/403`, nhưng log/tiến trình hoạt động bình thường | Role của user Nexus hoặc credential CI không đúng | Kiểm tra RBAC/realms/tokens bên trong Nexus; đây thường **không** phải lỗi OS service account |
| Không kết nối được cổng `80/443` khi chạy non-root | Bind cổng đặc quyền cần quyền hệ thống ngoài phạm vi service account | Dùng reverse proxy/load balancer chạy riêng ở `443`, forward vào cổng Nexus không đặc quyền |

Các câu lệnh điều tra hữu ích trên Linux:

```bash
systemctl cat nexus.service
systemctl show nexus.service -p User -p Group -p MainPID
sudo journalctl -u nexus.service --since '30 minutes ago' --no-pager

# Sửa đường dẫn theo thông báo lỗi hoặc cấu hình runtime thực tế.
namei -l /opt/sonatype-work/nexus3/log
ls -ld /opt/sonatype-work/nexus3 /opt/sonatype-work/nexus3/log
findmnt -T /opt/sonatype-work/nexus3 -o TARGET,FSTYPE,OPTIONS
```

**Lưu ý với thao tác sửa lỗi:** không chạy lại Nexus bằng root chỉ để “cho chạy được”, không xóa database, không vô hiệu hóa SELinux hoặc remount toàn bộ máy chủ mà chưa biết nguyên nhân. Khi thay đổi owner của dữ liệu hiện hữu, phải dừng tiến trình và bảo vệ khả năng khôi phục vì database/blob store có thể đang ghi đồng thời.

## 9. Bài thực hành có tiêu chí nghiệm thu

**Bối cảnh:** Một doanh nghiệp mới thiết lập Nexus để CI/CD publish thư viện Java vào `maven-releases`, gói npm vào `npm-hosted`, Docker image vào `docker-hosted`, đồng thời proxy Maven Central và npm registry. Nhóm nền tảng phải chứng minh Nexus hoạt động bằng service account ít quyền.

Thực hiện trên VM/lab hoặc staging được phép cấu hình, theo thứ tự:

1. **Khảo sát:** ghi version Nexus, đường dẫn cài đặt và dữ liệu, launcher hiện có, user process, cổng mạng, loại blob store, trạng thái backup.
2. **Tạo danh tính:** tạo Linux user/group `nexus` (hoặc chọn UID tương đương cho container), bảo đảm không có quyền sudo và tài khoản có đủ khả năng chạy launcher.
3. **Gán quyền:** kiểm tra từng đường dẫn cài đặt, `data`, `log`, `tmp`, blob store, chứng chỉ; sửa owner/ACL trên đúng phạm vi.
4. **Cấu hình dịch vụ:** dùng `systemd` với `User=nexus`, `Group=nexus`, tự khởi động; quan sát thông tin PID/UID và log.
5. **Thử chức năng:** từ CI hoặc máy khách thử tải Maven/npm, upload một artifact thử nghiệm với account publisher và kéo Docker image; xác minh user không được phép ghi bị từ chối.
6. **Thử vòng đời:** restart service, khởi động lại VM trong lab và xác nhận data/blob, cấu hình và log được giữ nguyên; kiểm tra status, dung lượng và cảnh báo.

| Điều kiện PASS | Bằng chứng cần lưu |
| --- | --- |
| Process Nexus chạy dưới service account đã định | `systemctl show`, `ps`/process UID hoặc `docker exec id` |
| User không có sudo/root, chỉ đủ quyền cần dùng | `id`, thông tin role/ACL, bảng quyền theo đường dẫn |
| Nexus khởi động và tạo log/tmp/blob dưới quyền phù hợp | Log khởi động, owner file mới, quyền truy cập data dir |
| Maven/npm/Docker hoạt động theo đúng RBAC | Log pipeline publish/consume và kết quả kiểm tra account bị từ chối |
| Restart không làm mất artifact hoặc cấu hình | Kết quả tải lại artifact và đối chiếu checksum/digest trước/sau |
| Có tài liệu vận hành và quyền rõ ràng cho nâng cấp/restore | Checklist owner, backup, điểm mount, unit config và quy trình đổi quyền |

**Câu hỏi kiểm tra:** (1) Vì sao không chạy Nexus bằng `root` dù thao tác với thư mục dữ liệu đơn giản hơn? (2) User Linux `nexus` và user Nexus `admin` khác nhau ở điểm nào? (3) Nếu `docker exec nexus id` cho UID 200 nhưng host bind mount thuộc root và chỉ root được ghi, vì sao container vẫn lỗi? (4) Khi gặp `Permission denied`, tại sao cần kiểm tra cả thư mục cha, `tmp`, ACL/SELinux và blob store thực tế?

Khi các điều kiện PASS được xác nhận, hệ thống đã có cơ sở quyền hạn rõ ràng để tiếp tục thiết lập hosted/proxy/group repository, token CI/CD, chính sách lưu giữ, sao lưu và xử lý sự cố mà không phụ thuộc vào quyền quản trị của tiến trình Nexus.

## 10. Tài liệu tham khảo chính thức

- [Sonatype — Run as a Service](https://help.sonatype.com/en/run-as-a-service.html): service account và cấu hình `systemd`, `nexus.rc`, Windows service.
- [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): tài khoản OS, shell hợp lệ, khuyến nghị không chạy root và giới hạn file descriptor.
- [Sonatype — Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): nguyên tắc quyền tối thiểu và quyền đọc/ghi của service account.
- [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `$data-dir`, `nexus.vmoptions`, Java temp và `noexec`.
- [Sonatype — Docker image `sonatype/nexus3`](https://github.com/sonatype/docker-nexus3): UID 200, `/nexus-data` và cách mount dữ liệu bền vững.
