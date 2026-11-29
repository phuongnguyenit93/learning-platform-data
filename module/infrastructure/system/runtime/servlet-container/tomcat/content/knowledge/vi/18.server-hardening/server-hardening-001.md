# Tài khoản chạy Tomcat với quyền tối thiểu

Apache Tomcat là một tiến trình Java có thể nhận kết nối mạng, đọc cấu hình, nạp WAR, tạo thread, ghi log và truy cập database qua JNDI hoặc thư viện ứng dụng. Nếu tiến trình này chạy bằng tài khoản có quyền quá rộng, một lỗ hổng trong Servlet, thư viện hoặc cấu hình Tomcat có thể dẫn đến việc sửa file hệ thống, lấy bí mật của dịch vụ khác hoặc chiếm quyền quản trị máy chủ. Vì vậy, **cho Tomcat chạy bằng một tài khoản dịch vụ riêng với đặc quyền tối thiểu (least privilege)** là một bước căn bản của server hardening.

Bài học tập trung vào ba quyết định thực tế: **Tomcat chạy dưới danh tính hệ điều hành nào, danh tính đó được phép đọc/ghi những đường dẫn nào, và những đặc quyền bổ sung có thực sự cần thiết không**. Nội dung bao gồm Linux/systemd, Windows Service, mô hình `CATALINA_HOME`/`CATALINA_BASE`, quyền trên WAR, TLS private key, cổng mạng, container, kiểm thử và quy trình vận hành production.

Cấp quyền tối thiểu **không thay thế** vá lỗi Tomcat/JDK, kiểm tra phân quyền trong Servlet, HTTPS, giám sát hay kiểm soát mạng. Nó giới hạn hậu quả khi một lớp phòng thủ khác thất bại.

## 1. Least privilege trong ngữ cảnh Tomcat là gì?

Nguyên tắc quyền tối thiểu nói rằng một tiến trình chỉ được cấp những quyền cần thiết để thực hiện chức năng được giao, trong khoảng thời gian cần thiết. Với Tomcat, điều đó thường có nghĩa:

- Chạy với **UID/GID hoặc service identity riêng**, không chạy dưới root/Administrator/LocalSystem.
- Được **đọc** binary, cấu hình, WAR và trust material cần thiết.
- Chỉ được **ghi** log, thư mục tạm, thư mục biên dịch JSP, dữ liệu runtime được cho phép.
- Không được sửa binary, script khởi động, cấu hình bảo mật hoặc WAR đã được phê duyệt.
- Không mặc nhiên được nghe cổng đặc quyền, quản lý service khác, thay kernel settings hay đọc bí mật của ứng dụng khác.
- Chỉ có network ingress/egress, certificate và cơ sở dữ liệu thực sự cần cho nhiệm vụ.

Sơ đồ ranh giới quyền:

```mermaid
flowchart TB
    ADMIN["Tài khoản deploy / vận hành<br/>quản lý binary, config, WAR"]
    TOMCAT["Tài khoản dịch vụ tomcat<br/>chạy JVM và xử lý request"]
    BIN["CATALINA_HOME/bin, lib<br/>read + execute"]
    CONF["CATALINA_BASE/conf<br/>read"]
    WAR["CATALINA_BASE/webapps<br/>read trong mô hình immutable"]
    RUNTIME["logs, temp, work<br/>read + write"]
    SECRET["TLS keystore / secret được cấp<br/>read theo nhu cầu"]
    OTHER["/root, key SSH, secret dịch vụ khác<br/>không có quyền"]
    ADMIN -->|"quản lý artifact"| BIN
    ADMIN -->|"triển khai"| CONF
    ADMIN -->|"triển khai"| WAR
    TOMCAT -->|"r-x"| BIN
    TOMCAT -->|"r--"| CONF
    TOMCAT -->|"r--"| WAR
    TOMCAT -->|"rw-"| RUNTIME
    TOMCAT -->|"r--"| SECRET
    TOMCAT -. "không truy cập" .-> OTHER
```

Đối với thư mục, ký hiệu `x` còn có nghĩa được đi qua thư mục để mở file bên trong. Vì vậy, có quyền đọc file nhưng thiếu quyền traverse ở thư mục cha vẫn có thể gây lỗi `Permission denied`.

## 2. Vì sao không chạy Tomcat bằng root?

Root trên Linux có khả năng vượt qua nhiều giới hạn DAC (discretionary access control), thay đổi quyền file và thực hiện thao tác quản trị hệ thống. Nếu một web application bị remote code execution và Java process đang chạy bằng root, kẻ tấn công có thể có quyền vượt xa phạm vi dữ liệu của ứng dụng.

Những sai lầm thường thấy:

- Dùng `sudo ./catalina.sh run` chỉ vì Tomcat chưa đọc được file.
- Đổi toàn bộ `CATALINA_BASE` thành `777` để tránh lỗi ghi.
- Cho Tomcat chạy bằng root để bind trực tiếp TCP 443.
- Đặt Tomcat trong nhóm có quyền đọc tất cả private key hoặc backup.
- Chạy nhiều ứng dụng có mức độ tin cậy khác nhau dưới một tài khoản có thể sửa file của nhau.

Giải pháp đúng là xác định **chính xác file hoặc cổng đang thiếu quyền** rồi sửa ranh giới quyền tương ứng. Không nâng cả tiến trình lên root để giải quyết một lỗi truy cập cục bộ.

Trên Windows, nguyên tắc tương tự: tránh dùng LocalSystem hoặc Administrator cho service nếu không có nhu cầu bắt buộc đã được đánh giá.

## 3. Mô hình tài khoản dịch vụ riêng trên Linux

Một Tomcat instance thường phù hợp với một tài khoản không đăng nhập tương tác, chẳng hạn user `tomcat` và group `tomcat`. Tài khoản này không được dùng như tài khoản deploy, không có quyền sudo chung và không sở hữu các file cấu hình do người vận hành quản lý.

Một mẫu tạo user trên Linux có `useradd` (cần quyền quản trị, cú pháp có thể khác giữa distro):

```bash
# Kiểm tra trước khi tạo để không trùng user/group.
getent group tomcat
getent passwd tomcat

# Chỉ thực hiện nếu group/user chưa tồn tại.
sudo groupadd --system tomcat
sudo useradd --system \
  --gid tomcat \
  --home-dir /var/lib/tomcat \
  --shell /usr/sbin/nologin \
  tomcat
```

Đường dẫn `/usr/sbin/nologin` khác nhau theo distribution; cần kiểm tra thực tế. Nếu máy đã có package Tomcat tạo user dịch vụ, **tái sử dụng tài khoản do package quản lý** thay vì tạo account thứ hai.

Kiểm tra danh tính:

```bash
id tomcat
getent passwd tomcat
getent group tomcat
```

Tài khoản này nên:

1. Không có mật khẩu đăng nhập tương tác.
2. Không thuộc các nhóm quản trị như `sudo`, `wheel` hoặc `docker` nếu không thật sự cần.
3. Không dùng chung với dịch vụ web/app khác có vùng dữ liệu khác nhau.
4. Chỉ có quyền đọc/ghi với tập tài nguyên đã liệt kê.
5. Có ownership, lifecycle và quy trình thu hồi rõ ràng.

**Không nên chỉ dựa vào shell `nologin`.** Nó giảm một cách đăng nhập tương tác nhưng không ngăn tiến trình chạy dưới UID đó, cũng không thay thế ACL hay sandbox.

## 4. Tách tài khoản chạy ứng dụng khỏi tài khoản triển khai

Một thiết kế phòng thủ tốt tách hai vai trò:

| Vai trò | Quyền hợp lý | Không nên làm |
|---|---|---|
| **Service account `tomcat`** | Đọc binary/cấu hình/WAR, ghi dữ liệu runtime cho phép | Sửa WAR, `server.xml`, script khởi động |
| **Deployment operator/CI** | Cài artifact mới theo quy trình, cập nhật cấu hình được phê duyệt | Dùng identity này để xử lý HTTP request |
| **System administrator** | Quản lý systemd, user/group, SELinux/ACL, backup | Chạy Java webapp bằng root thường xuyên |
| **Secret manager/PKI operator** | Phát hành/thay key và certificate theo policy | Phân phối private key không kiểm soát |

Sơ đồ:

```mermaid
flowchart LR
    CI["CI / deployment identity"]
    ART["Artifact WAR đã kiểm tra"]
    READONLY["Thư mục deployment<br/>do root/deployer quản lý"]
    TOMCAT["JVM chạy user tomcat"]
    DATA["logs / temp / work"]
    CI --> ART --> READONLY
    TOMCAT -->|"read-only"| READONLY
    TOMCAT -->|"read-write"| DATA
```

Khi service account có thể tự sửa JAR/WAR hoặc script khởi động, một vụ khai thác ứng dụng có thể trở thành **persistence**: sửa artifact để mã độc sống lại sau restart. Tách quyền ghi deploy khỏi quyền chạy giảm rủi ro đó.

Tuy nhiên, nếu ứng dụng chủ đích cho phép upload file hoặc quản lý plugin, cần thiết kế vùng lưu dữ liệu riêng chứ không mở quyền ghi toàn bộ webapps.

## 5. CATALINA_HOME và CATALINA_BASE: phân vùng quyền rõ ràng

Tomcat hỗ trợ tách bản cài đặt khỏi dữ liệu một instance.

| Đường dẫn | Nội dung | Quyền của `tomcat` thường cần |
|---|---|---|
| `CATALINA_HOME/bin` | Script khởi chạy, thành phần khởi động | Đọc và thực thi; không ghi |
| `CATALINA_HOME/lib` | Tomcat JAR và API container | Đọc; không ghi |
| `CATALINA_BASE/conf` | `server.xml`, `web.xml`, `context.xml` và cấu hình | Đọc; không ghi |
| `CATALINA_BASE/webapps` | WAR hoặc ứng dụng đã triển khai | Đọc; mô hình ghi phụ thuộc chính sách deploy |
| `CATALINA_BASE/logs` | Log khi cấu hình file logging | Ghi vào thư mục/file cần thiết |
| `CATALINA_BASE/temp` | File tạm của Tomcat/ứng dụng | Đọc/ghi |
| `CATALINA_BASE/work` | JSP compile và work cache | Đọc/ghi |
| Thư mục upload/runtime bên ngoài | File người dùng hoặc dữ liệu ứng dụng | Chỉ ghi phần được giao |
| Keystore / truststore | Key/certificate cần cho TLS | Đọc đúng các file cần thiết |

Sơ đồ ví dụ:

```text
/opt/tomcat/                    CATALINA_HOME
  bin/                          root quản lý, tomcat đọc/chạy
  lib/                          root quản lý, tomcat đọc

/srv/tomcat/                    CATALINA_BASE
  conf/                         root quản lý, tomcat đọc
  webapps/                      root/deployer quản lý
  logs/                         tomcat được ghi
  temp/                         tomcat được ghi
  work/                         tomcat được ghi

/etc/tomcat-secrets/            secret được cấp đúng phạm vi
  server-identity.p12           root quản lý, tomcat được đọc
```

Nếu nhiều Tomcat instance chia sẻ cùng `CATALINA_HOME` nhưng có `CATALINA_BASE` riêng, mỗi instance nên có quyền runtime theo đúng danh tính của nó. Không để một instance có quyền ghi cấu hình hoặc dữ liệu runtime của instance khác nếu không có yêu cầu chính đáng.

## 6. Ví dụ thiết lập ownership và permission cho thư mục

Ví dụ dưới đây minh họa một Tomcat **được triển khai immutable**, trong đó service không sửa cấu hình, WAR hay thư viện. Lệnh quản trị phải được xét trên đúng máy và đường dẫn; **không chạy nguyên khối trên server đang hoạt động khi chưa kiểm tra file hiện có**.

```bash
# Thư mục cài Tomcat: do quản trị hệ thống sở hữu.
sudo chown -R root:root /opt/tomcat
sudo chmod -R go-w /opt/tomcat

# Gốc instance, cấu hình và thư mục deployment.
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat/conf
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat/webapps

# Vùng runtime: chỉ tài khoản dịch vụ được ghi.
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/logs
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/temp
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/work

# File cấu hình/ WAR sau khi đã được triển khai.
sudo chown root:tomcat /srv/tomcat/conf/server.xml
sudo chmod 0640 /srv/tomcat/conf/server.xml
sudo chown root:tomcat /srv/tomcat/webapps/orders.war
sudo chmod 0640 /srv/tomcat/webapps/orders.war
```

**Giả định của ví dụ:** `/opt/tomcat` và các file đã tồn tại với quyền execute hợp lý; `/srv/tomcat` không có ACL hoặc cấu trúc symlink bất thường. `chmod -R go-w` loại quyền ghi của group/other nhưng không thay thế việc xác minh owner/mode từng file.

Cần kiểm tra các thư mục cha (`/srv`, `/opt`, `/etc`) có quyền traverse cho account hay không. Không dùng `chmod 777` để tránh cấu hình đúng owner/group.

**Tính khả thi của webapps read-only phụ thuộc cách deploy.** Nếu Tomcat được cấu hình `unpackWARs="true"` và cần bung WAR ngay trong `webapps`, nó có thể cần quyền ghi tại appBase trong giai đoạn deploy. Khi theo mô hình immutable, có thể deploy ứng dụng đã bung bởi CI/deployer hoặc dùng WAR trực tiếp với `unpackWARs="false"` (nếu ứng dụng tương thích), đồng thời giữ `work`/`temp` writable. Đừng vừa khóa appBase vừa giả định tất cả chiến lược auto-deploy vẫn hoạt động.

## 7. Linux mode bits và nguyên tắc không cấp thừa quyền

Trên Linux/Unix, mỗi file có quyền **owner/group/other** và ba bit cơ bản:

- `r`: đọc nội dung file hoặc liệt kê mục trong thư mục.
- `w`: thay đổi file; trên thư mục cho phép tạo/xóa/đổi tên entry theo các điều kiện khác.
- `x`: thực thi file; với thư mục là quyền traverse.

Các mode thường gặp:

| Mode | Ví dụ | Ý nghĩa khái quát |
|---|---|---|
| `0750` | Thư mục conf/secret | Owner có rwx; group có r-x; others không có |
| `0755` | Script/thư mục public read-only | Owner rwx; group/other r-x |
| `0640` | File cấu hình/keystore root:tomcat | Owner rw; group r; others không có |
| `0600` | Private key thuộc trực tiếp service owner | Chỉ owner r/w |
| `027` | umask | Loại quyền group-write và other trên file mới (theo mode ban đầu) |

Một file `server.xml` thường không cần executable bit. Script `catalina.sh` cần đọc và thực thi, nhưng không cần Tomcat được quyền ghi vào script đó.

Quyền POSIX còn có thể bị chi phối bởi ACL, SELinux/AppArmor và chính sách mount. Nếu mode bits trông đúng nhưng process vẫn bị từ chối, phải xem toàn bộ các lớp enforcement.

## 8. Kiểm tra quyền trước khi khởi động

Trước khi cho service khởi động, dùng tài khoản đang được cấu hình làm Tomcat service identity để kiểm tra đúng đường dẫn.

```bash
# Những file Tomcat phải đọc.
sudo -u tomcat test -r /srv/tomcat/conf/server.xml &&
  echo "server.xml readable"

sudo -u tomcat test -r /srv/tomcat/webapps/orders.war &&
  echo "WAR readable"

# Những nơi Tomcat cần ghi.
sudo -u tomcat test -w /srv/tomcat/logs &&
  echo "logs writable"

sudo -u tomcat test -w /srv/tomcat/work &&
  echo "work writable"

# Cấu hình và binary không được writable bởi runtime account.
sudo -u tomcat test ! -w /srv/tomcat/conf/server.xml &&
  echo "server.xml protected"

sudo -u tomcat test ! -w /opt/tomcat/bin/catalina.sh &&
  echo "catalina.sh protected"
```

Các test này kiểm tra khả năng đọc/ghi dưới user được chỉ định, chưa kiểm tra hết đường dẫn do JSP, third-party library hoặc app tạo trong quá trình hoạt động.

Có thể xem đường dẫn và quyền qua:

```bash
namei -l /srv/tomcat/conf/server.xml
stat -c '%U:%G %a %n' /srv/tomcat/conf/server.xml
getfacl /srv/tomcat/conf/server.xml
```

`getfacl` có thể cần cài package phù hợp. Khi quyền có vẻ khác mong đợi, kiểm tra cả ACL và group membership hiện tại của process; thay đổi group membership thường yêu cầu khởi động lại process mới có hiệu lực.

## 9. Chạy Tomcat bằng systemd với User/Group riêng

Thay vì khởi động thủ công trong terminal root, có thể tạo unit chạy foreground dưới user dịch vụ. Ví dụ **minh họa**:

```ini
[Unit]
Description=Apache Tomcat - least privilege
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/srv/tomcat

Environment=JAVA_HOME=/usr/lib/jvm/java-21-openjdk
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat

ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5
UMask=0027

[Install]
WantedBy=multi-user.target
```

Điểm chính:

- `User=tomcat` / `Group=tomcat` là danh tính thực thi.
- `catalina.sh run` chạy JVM ở foreground theo phương thức script của Tomcat; phù hợp hơn mô hình tự daemonize nếu dùng `Type=simple`.
- `CATALINA_BASE` xác định instance; `CATALINA_HOME` xác định bản cài.
- `UMask=0027` giảm quyền mặc định trên file mới tạo.
- `Restart=on-failure` là chính sách restart khi tiến trình lỗi, cần kết hợp chiến lược readiness và shutdown.
- Đường dẫn JAVA_HOME phải được thay bằng JDK thực sự có trên host.

Đường dẫn chứa unit thường do quản trị OS quản lý (ví dụ `/etc/systemd/system/tomcat.service`). File unit phải do root quản lý và **không writable bởi tài khoản tomcat**; nếu không, một vụ xâm nhập Tomcat có thể thay lệnh khởi động để thực thi mã khác vào lần restart.

Không đưa mật khẩu keystore, database hoặc API token dạng rõ vào unit hay các biến môi trường vô bảo vệ chỉ vì dễ cấu hình. Environment variable có giới hạn bảo mật, có thể bị quan sát bởi người có đặc quyền thích hợp; nên dùng cơ chế secret/credential phù hợp với hệ điều hành và ứng dụng.

## 10. Bổ sung systemd sandboxing

`User=tomcat` là lớp đầu tiên. systemd còn có các tùy chọn giới hạn quyền filesystem và kernel mà service có thể dùng. Một cấu hình cứng hơn có thể thêm vào section `[Service]`:

```ini
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/tomcat/logs /srv/tomcat/temp /srv/tomcat/work

CapabilityBoundingSet=
AmbientCapabilities=
RestrictSUIDSGID=true
LockPersonality=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
```

Ý nghĩa:

| Tùy chọn | Mục đích |
|---|---|
| `NoNewPrivileges=true` | Giảm khả năng tăng đặc quyền qua exec |
| `PrivateTmp=true` | Cách ly vùng tmp của service so với môi trường host |
| `ProtectSystem=strict` | Đặt phần lớn filesystem ở chế độ read-only trong mount namespace của service |
| `ProtectHome=true` | Hạn chế truy cập `/home`, `/root` và một số vùng user data |
| `ReadWritePaths=...` | Cho phép service ghi chính xác các thư mục runtime cần thiết |
| `CapabilityBoundingSet=` | Không cấp Linux capabilities từ bounding set |
| `AmbientCapabilities=` | Không cấp ambient capabilities |
| `RestrictSUIDSGID=true` | Hạn chế hành vi setuid/setgid liên quan |
| `ProtectKernelTunables=true` | Bảo vệ các đường dẫn cấu hình kernel |
| `ProtectKernelModules=true` | Hạn chế thao tác liên quan nạp module kernel |
| `ProtectControlGroups=true` | Hạn chế sửa cgroup |

**Không sao chép nguyên cấu hình này vào mọi môi trường mà không thử nghiệm.** Ứng dụng có thể cần vùng upload, thư mục dữ liệu ngoài, truststore được mount, thư mục native library, UNIX socket hoặc tài nguyên khác. Một `ReadWritePaths` thiếu có thể khiến ứng dụng khởi động được nhưng lỗi khi chạy một chức năng ít dùng.

`ReadWritePaths` không tự cấp quyền ghi theo DAC: service vẫn phải có owner/group/ACL phù hợp. Ngược lại, một path writable theo DAC có thể bị mount sandbox làm read-only. Hai lớp cần được kiểm tra độc lập.

## 11. Cổng 80/443 và CAP_NET_BIND_SERVICE

Trên Linux, lắng nghe cổng thấp thường đòi hỏi quyền hoặc cơ chế capability phù hợp (mặc định các port dưới 1024, dù kernel có thể cấu hình khác). Đây là lý do một số người chạy Tomcat bằng root để mở HTTPS 443. Cách này làm mở rộng quyền không cần thiết.

Kiến trúc được khuyến nghị trong nhiều môi trường:

```mermaid
flowchart LR
    INTERNET["Client ngoài Internet"]
    EDGE["Nginx / Apache httpd / LB<br/>bind :443"]
    TOMCAT["Tomcat user không đặc quyền<br/>listen 127.0.0.1:8080"]
    INTERNET -->|"HTTPS"| EDGE
    EDGE -->|"HTTP nội bộ hoặc HTTPS"| TOMCAT
```

Tomcat có thể nghe `8080` hoặc `8443` bằng user thường; reverse proxy/load balancer xử lý port 443. Nếu chặng proxy → Tomcat dùng HTTP, phải bảo vệ network path và xác định trust boundary rõ ràng; với topology không đáng tin cậy, nên bảo vệ bằng TLS/mTLS.

Nếu bắt buộc cho Tomcat bind trực tiếp 443, có thể cân nhắc cấp capability `CAP_NET_BIND_SERVICE` **chỉ cho service** theo phương thức hệ điều hành hỗ trợ; phải đánh giá tác động và giảm bounding set tương ứng. Tránh gắn `setcap` trực tiếp lên binary Java dùng chung bởi nhiều dịch vụ, vì nó có thể mở rộng đặc quyền cho các tiến trình Java khác.

Không cấp các capability rộng như `CAP_SYS_ADMIN` chỉ để xử lý vấn đề cổng hoặc file permission.

## 12. TLS certificate và private key: cho đọc nhưng không cho sửa

Một HTTPS Connector của Tomcat cần đọc private key/keystore lúc khởi tạo (và lúc reload certificate nếu có). Nhưng account chạy Tomcat không cần quyền đổi certificate hoặc chép private key đến nơi khác.

Ví dụ quyền trên PKCS#12:

```bash
sudo install -d -o root -g tomcat -m 0750 /etc/tomcat-secrets

sudo chown root:tomcat /etc/tomcat-secrets/server-identity.p12
sudo chmod 0640 /etc/tomcat-secrets/server-identity.p12

sudo -u tomcat test -r /etc/tomcat-secrets/server-identity.p12 &&
  echo "Keystore readable"
```

Giả định file `server-identity.p12` đã được tạo/triển khai an toàn; lệnh không tạo khóa mới. Các thư mục cha cũng phải cho phép traverse. Nếu group `tomcat` có nhiều tài khoản khác, mọi thành viên group có thể được đọc key: tốt nhất dùng group riêng chỉ chứa service account phù hợp.

**Quan trọng:** permission `0640` giới hạn đọc với user ngoài group, nhưng chính tiến trình Tomcat **phải có thể đọc private key** để phục vụ TLS. Nếu webapp bị RCE với cùng UID, kẻ tấn công có thể có khả năng truy cập key mà service được quyền đọc. Vì thế, least privilege không thay thế bảo mật ứng dụng, hardening và HSM/non-exportable key architecture nếu threat model yêu cầu.

Không lưu password keystore dạng rõ trong WAR, source repository, script world-readable hoặc log. Với systemd, cơ chế credentials/secret manager có thể giảm rủi ro lộ bí mật qua unit và environment, nhưng cần tích hợp thực tế với cách Tomcat nhận cấu hình password.

## 13. Quyền ghi khi deploy WAR và cấu hình unpackWARs

Quyền tối thiểu chỉ hoạt động khi chiến lược triển khai phù hợp. Có ít nhất ba mô hình:

| Mô hình | Ai ghi WAR và thư mục ứng dụng? | Hệ quả |
|---|---|---|
| Deploy immutable bởi CI/ops | Deployer/root ghi; Tomcat chỉ đọc | Giảm khả năng process tự sửa artifact |
| Tomcat tự unpack WAR khi startup | Tomcat cần ghi appBase hoặc vị trí giải nén được cấu hình | Tăng bề mặt ghi, cần quản lý chính xác |
| Manager/web deployment runtime | Tomcat/Manager có thể ghi hoặc thay WAR theo policy | Cần bảo vệ endpoint, credential, role và quyền filesystem nghiêm ngặt |

Ví dụ một Host ưu tiên WAR không giải nén và không hot-deploy:

```xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="false"
      autoDeploy="false"
      deployOnStartup="true">
</Host>
```

Đây chỉ là ví dụ cấu hình cho môi trường phù hợp, không phải bảo đảm mọi ứng dụng đều chạy được khi không giải nén WAR. Một số ứng dụng/thư viện giả định tài nguyên có filesystem path thực, trong khi `ServletContext.getRealPath()` có thể trả `null` trong mô hình packaged deployment.

Nếu ứng dụng cần ghi upload/temp, **không ghi vào WAR hoặc thư mục thư viện**. Hãy cấp một đường dẫn dữ liệu riêng với quota, backup và kiểm tra đường dẫn; `getResourceAsStream()` phù hợp hơn `getRealPath()` khi chỉ đọc tài nguyên đóng gói.

## 14. Quyền trên log, work và temp

Những vùng này cần được xử lý khác với binary và cấu hình:

- `logs`: container hoặc logging handler có thể tạo file và rotate log. Nếu dùng `journald` hoặc stdout, file logging vẫn có thể tồn tại tùy cấu hình.
- `work`: chứa JSP generated source/class và dữ liệu work/manager tùy phiên bản/cấu hình.
- `temp`: dùng cho thư mục/file tạm của container và ứng dụng.

Nên cấp quyền ghi cho service account với phạm vi tối thiểu và `UMask` chặt chẽ. Nhưng writable không có nghĩa không cần hardening: nếu attacker có thể sửa JSP class được tạo hoặc file library mà classloader nạp, đó có thể trở thành vùng thực thi code.

Khuyến nghị:

1. Đặt log và temp trên filesystem/volume có kiểm soát dung lượng.
2. Giới hạn quyền đọc log, nhất là log có thông tin người dùng.
3. Dùng rotation/retention để tránh đầy disk và downtime.
4. Không đặt thư mục upload công khai ở vị trí Tomcat có thể tự động deploy/exe code.
5. Không cấp quyền ghi cho account dùng bởi nhiều ứng dụng không tin nhau nếu chưa có ranh giới bổ sung.
6. Dọn file tạm qua lifecycle phù hợp; không dùng `rm -rf` trên đường dẫn được ghép từ input chưa xác thực.

Với Java, `java.io.tmpdir` phải trỏ tới vùng mà JVM thực sự ghi được khi đã bật systemd sandbox hoặc container read-only filesystem.

## 15. Cô lập nhiều instance và nhiều ứng dụng

Nếu nhiều Tomcat instance có nhiệm vụ và mức độ tin cậy khác nhau, một user chung tên `tomcat` cho mọi instance có thể tạo vấn đề: process ở instance A có thể đọc hoặc sửa file runtime của instance B nếu cùng UID.

Một mô hình tách biệt hơn:

```text
Instance A: tomcat-orders
  UID: tomcat-orders
  CATALINA_BASE: /srv/tomcat-orders
  Secrets: /etc/tomcat-orders-secrets

Instance B: tomcat-reports
  UID: tomcat-reports
  CATALINA_BASE: /srv/tomcat-reports
  Secrets: /etc/tomcat-reports-secrets

CATALINA_HOME có thể là binary chung, read-only cho cả hai.
```

Trong **một** Tomcat instance, nhiều WAR có Webapp ClassLoader riêng nhưng thường vẫn chạy dưới **cùng một OS process/UID**. Classloader isolation **không phải OS security boundary**. Một ứng dụng bị xâm nhập có thể truy cập các tài nguyên OS mà Tomcat process được phép đọc/ghi, kể cả file của ứng dụng khác cùng UID nếu không có giới hạn bổ sung.

Nếu các WAR thuộc tenant không tin nhau hoặc có yêu cầu cách ly dữ liệu nghiêm ngặt, cần cân nhắc **separate Tomcat processes, service accounts, containers hoặc VM** thay vì chỉ dựa vào mỗi Webapp ClassLoader.

## 16. Chạy Tomcat bằng Windows Service account với quyền tối thiểu

Windows có mô hình Service Control Manager (SCM), account, token và ACL riêng. Không nên để Tomcat service chạy mặc định bằng quyền `LocalSystem` nếu ứng dụng không cần quyền đó.

Các lựa chọn có thể gồm:

- **Virtual service account** gắn với đúng service name (tùy cách cài đặt).
- **Local dedicated user** được cấu hình quyền chạy service.
- **Domain account hoặc gMSA** khi cần nhận diện mạng có quản trị tập trung.

Cần cấp quyền `Log on as a service` theo cơ chế Windows/Group Policy phù hợp, đồng thời hạn chế quyền interactive logon và các đặc quyền không cần thiết. Không đưa service account vào local Administrators chỉ để tránh lỗi mở file.

Kiểm tra service identity (PowerShell):

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
    Select-Object Name, StartName, State, PathName
```

Tên `Tomcat10` chỉ mang tính ví dụ; hãy dùng service name thực tế. Xem quyền NTFS:

```powershell
icacls "C:\Tomcat\conf\server.xml"
icacls "C:\Tomcat\logs"
icacls "C:\Tomcat\webapps"
```

Ma trận ACL mong muốn:

| Vị trí | Windows service identity |
|---|---|
| Tomcat `bin`, `lib` | Read & Execute |
| `conf`, keystore cần dùng | Read |
| WAR đã triển khai | Read & Execute theo file type/quy trình |
| `logs`, `temp`, `work` | Modify trong phạm vi cần |
| Source deployment credentials, file của service khác | Không có access |

NTFS ACL có inheritance và quyền theo nhóm; phải kiểm tra **effective access** của service account. Không áp dụng lệnh `icacls /reset` hoặc xóa inheritance hàng loạt trên production khi chưa biết ACL hiện tại và cơ chế quản lý của tổ chức.

## 17. Quyền với database, JNDI và tài nguyên bên ngoài

OS account chạy Tomcat và tài khoản database là **hai danh tính khác nhau**. Dù Java process chạy bằng user OS `tomcat`, ứng dụng vẫn có thể kết nối database bằng credential của datasource.

Cần áp dụng least privilege ở cả hai lớp:

- OS account chỉ đọc được cấu hình/JNDI secret cần thiết.
- DB principal chỉ được `SELECT`/`INSERT`/`UPDATE` hoặc quyền thực sự cần với schema/table được cấp.
- Tránh để runtime DB user có quyền `CREATE USER`, `DROP DATABASE` hoặc quản trị schema khi không cần.
- Dùng tài khoản riêng cho migration/schema deployment nếu yêu cầu quyền DDL.
- Không dùng một credential DB dùng chung cho mọi ứng dụng nếu có thể tách.

Nếu dùng JNDI DataSource do Tomcat quản lý, JDBC driver có thể cần ở Common loader, nhưng điều đó **không làm tăng quyền OS** của service account. Quyền class loading, quyền filesystem và quyền database là ba bề mặt độc lập.

Một tiến trình bị xâm nhập có thể dùng những quyền DB mà ứng dụng được cấp, vì vậy việc tách quyền database là rất quan trọng ngay cả khi OS account đã bị giới hạn.

## 18. Network ingress, egress và các socket

Tài khoản hệ điều hành không phải cơ chế firewall. Một process không đặc quyền vẫn thường có thể mở nhiều kết nối outbound và bind các port không đặc quyền nếu network policy cho phép.

Nên xác định:

| Luồng | Kiểm soát |
|---|---|
| Internet → proxy | Chỉ các cổng public được phê duyệt |
| Proxy → Tomcat | Chỉ proxy/trusted subnet tới 8080/8443 backend |
| Tomcat → database | Chỉ DB host/port được phép |
| Tomcat → API nội bộ | Chỉ các endpoint/service cần thiết |
| Tomcat → DNS/PKI/OCSP | Theo policy và nhu cầu thực tế |
| Tomcat → Internet tùy ý | Mặc định hạn chế nếu kiến trúc cho phép |
| Tomcat JMX/management | Không public; có auth, TLS, firewall/SSH tunnel khi cần |

Có thể kết hợp systemd network sandbox, host firewall, Kubernetes NetworkPolicy và policy của cloud VPC. Tuy nhiên, việc chặn toàn bộ egress có thể phá DNS, CRL/OCSP, xác thực bên ngoài hoặc telemetry. Hãy inventory dependency trước khi siết.

Nếu Tomcat chỉ nhận request từ proxy trên cùng host, binding Connector tới loopback (khi topology phù hợp) giảm bề mặt truy cập trực tiếp.

## 19. SELinux, AppArmor và ACL bổ sung

Least privilege bằng Unix user/group có thể được tăng cường với **mandatory access control (MAC)**, ví dụ SELinux hoặc AppArmor.

- **SELinux** có thể giới hạn process theo domain và label của file/socket.
- **AppArmor** có thể giới hạn khả năng truy cập theo profile gắn với executable/process.
- **Filesystem ACL** cho phép cấp quyền tinh hơn owner/group/other nhưng vẫn thuộc cơ chế discretionary access control.

Một ví dụ sự cố: service có quyền POSIX đọc `/etc/tomcat-secrets/server.p12` nhưng bị SELinux từ chối vì file có label không phù hợp. Không nên tắt SELinux toàn máy để xử lý. Cần xem audit log, đối chiếu policy và điều chỉnh label/quy tắc theo quy trình quản trị.

Không giả định systemd `ProtectSystem=strict` thay thế SELinux/AppArmor hoặc ngược lại. Mỗi lớp áp đặt những giới hạn khác nhau.

Trong container, cơ chế AppArmor/SELinux/seccomp có thể do runtime và platform kiểm soát; cần kết hợp policy của platform với quyền file nội bộ.

## 20. Tomcat trong container: runAsNonRoot và read-only filesystem

Với Docker/Kubernetes, không nên mặc định container an toàn chỉ vì JVM chạy trong container. Container có thể chạy bằng root bên trong, mount thư mục host hoặc có Linux capabilities không cần thiết.

Ví dụ các trường Kubernetes cần quan tâm:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: tomcat-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: tomcat
      image: example-registry/tomcat-app:approved-tag
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tomcat-work
          mountPath: /usr/local/tomcat/work
        - name: tomcat-temp
          mountPath: /usr/local/tomcat/temp
  volumes:
    - name: tomcat-work
      emptyDir: {}
    - name: tomcat-temp
      emptyDir: {}
```

Đây chỉ là phần minh họa. Image thực tế còn có thể cần ghi logs, `java.io.tmpdir`, session persistence, cache, file upload hoặc thư mục runtime ngoài Tomcat. Các volume và permission phải khớp UID/GID được chọn; `fsGroup` không tự sửa mọi vấn đề quyền của image hoặc volume plugin.

Không dùng image tag trôi nổi cho production nếu cần reproducibility; pin image digest/approved release, áp dụng image scanning và cập nhật bản vá. Không đưa private key hay database password vào image.

Nếu cần ghi log, cân nhắc xuất log ra stdout/stderr và để platform quản lý lưu trữ, nhưng phải xác minh Tomcat/JULI và ứng dụng thực sự ghi qua kênh đó.

## 21. Giới hạn tài nguyên và chống tác động dây chuyền

OS account riêng là một ranh giới, nhưng một tiến trình vẫn có thể chiếm tài nguyên CPU, RAM, disk, file descriptor và thread.

Một số biện pháp bổ sung:

- Giới hạn heap JVM theo dung lượng host/container và phần bộ nhớ native/JVM cần thiết.
- Đặt limits cho file descriptor, process/thread, memory và CPU ở mức service/container khi phù hợp.
- Cấu hình `maxThreads`, `maxConnections`, backlog và timeout Connector theo tải thực tế.
- Giới hạn dung lượng log, temp, upload và session attributes.
- Thiết lập readiness/liveness có chủ đích để tránh restart loop khi dependency tạm gián đoạn.
- Theo dõi GC, pool, request latency, file descriptor và số connection.

Ví dụ vài thuộc tính systemd có thể xem xét sau khi đo tải:

```ini
# Giá trị chỉ để minh họa; phải đo và điều chỉnh.
LimitNOFILE=65535
TasksMax=2048
MemoryMax=4G
```

Không đặt limits theo ví dụ rồi coi là tối ưu; một giới hạn quá thấp có thể làm Tomcat không mở đủ socket hoặc tạo đủ thread. Cần xét cả JVM native memory và memory của các thư viện native/JNI.

## 22. Kiểm chứng user thực tế của process và quyền service

Sau khi khởi động bằng systemd, xác nhận process Java đang chạy bằng đúng identity:

```bash
systemctl show tomcat.service -p User -p Group
systemctl status tomcat.service

# Kiểm tra account gắn với process Java do unit quản lý.
ps -eo pid,euser,egroup,comm | grep java
```

Đừng chỉ tin `User=tomcat` trong unit file; có thể đang chạy một Tomcat thứ hai khởi động thủ công bằng root, hoặc process cũ chưa restart sau khi thay unit.

Nếu biết PID cần kiểm tra:

```bash
ps -o pid,euser,egroup,comm -p <PID>
grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/<PID>/status
```

`<PID>` là placeholder cần thay bằng PID số thực; đừng gõ nguyên dấu ngoặc nhọn vào shell. `CapEff` là bitmask effective capabilities, cần giải mã hoặc đối chiếu với capability tooling nếu muốn biết chi tiết. Một số thông tin `/proc` có thể bị hạn chế theo distro/kernel.

Có thể dùng `systemd-analyze security tomcat.service` nếu systemd hỗ trợ để xem gợi ý tăng sandbox, nhưng đây **không phải chứng nhận ứng dụng an toàn** và không thay việc kiểm tra runtime.

## 23. Kiểm thử “được phép” và “bị từ chối” trong staging

Một cấu hình least privilege chỉ được xem là đúng khi qua cả hai nhóm test:

**Những thao tác bắt buộc phải thành công:**

1. Đọc `server.xml`, ứng dụng và thư viện Tomcat.
2. Đọc keystore/truststore cần thiết cho Connector TLS.
3. Tạo log (nếu dùng file logging).
4. Biên dịch JSP trong `work`.
5. Tạo file tạm/upload trong **vùng được cấp**.
6. Kết nối database/API nội bộ được phép.
7. Dừng/restart qua systemd hoặc orchestrator một cách kiểm soát.

**Những thao tác cần bị từ chối:**

1. Sửa `CATALINA_HOME/bin`, `CATALINA_HOME/lib`.
2. Sửa `server.xml`, unit service và chính sách bảo mật.
3. Thay WAR đã triển khai trong mô hình immutable.
4. Đọc secret của dịch vụ hoặc tenant khác.
5. Ghi file bên ngoài vùng runtime được cấp.
6. Dùng capability/đặc quyền quản trị chưa được chấp thuận.
7. Kết nối tới các endpoint mạng bị network policy chặn.

Không cần khai thác lỗ hổng hoặc tạo payload độc hại để kiểm thử. Có thể dùng lệnh kiểm tra permission, integration test có kiểm soát, sandbox test và quan sát audit logs trong môi trường staging.

Một lỗi `AccessDeniedException` sau hardening không nhất thiết cho thấy cần cấp quyền mới. Nó có thể báo rằng ứng dụng đang ghi sai chỗ (ví dụ lưu upload vào webapps) và nên sửa kiến trúc lưu trữ thay vì nới ACL.

## 24. Troubleshooting quyền truy cập và service startup

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Service khởi động thủ công nhưng lỗi qua systemd | User/Group, Environment, WorkingDirectory khác nhau | Xem unit, journal và env được cấp |
| Tomcat báo `Permission denied` trên server.xml | File hoặc thư mục cha thiếu quyền đọc/traverse | `namei -l`, `stat`, ACL |
| TLS Connector không load keystore | Service không đọc được file/key, password sai hoặc sandbox chặn | Kiểm tra keystore, `ReadWritePaths` nếu cần write, filesystem permission |
| JSP trả lỗi compile hoặc cache | `work` không writable | Owner, group, systemd sandbox, volume |
| Session persistence lỗi khi shutdown | Thư mục lưu state không writable hoặc loại Manager khác dự kiến | Kiểm tra Manager path và log |
| Không unpack được WAR | appBase read-only trong khi `unpackWARs=true` | Chỉnh mô hình deploy hoặc quyền giai đoạn deploy |
| 8080 hoạt động nhưng 443 không bind | Port đặc quyền hoặc đang được process khác dùng | Reverse proxy, capability policy, port listener |
| Có log ở terminal nhưng không thấy file | JULI handler, journald và thư mục logs khác nhau | Đường dẫn logging và unit stdout/stderr |
| Bị từ chối dù mode bits đúng | SELinux/AppArmor, ACL hoặc systemd sandbox | Audit log, profile, namespace và path |
| Service bị restart liên tục | App lỗi, limits/health/restart policy chưa phù hợp | journalctl, exit code, OOM/cgroup status |
| Chỉ lỗi trên Kubernetes | UID khác, readOnlyRootFilesystem, volume ownership, securityContext | Pod events, mount, fsGroup, startup logs |
| WAR A có thể đọc file của WAR B | Cả hai cùng JVM/UID hoặc permission quá rộng | Tách instance/UID hoặc trust boundary |
| Không truy cập database | DB privilege, firewall hoặc secret không đọc được | Phân biệt lỗi OS, network, DB auth |
| File upload thành công nhưng không lưu lâu | Ghi vào temp/container ephemeral filesystem | Chuyển sang persistent storage được cấp rõ ràng |

Chẩn đoán theo nguyên nhân gốc: **OS permission**, **MAC policy**, **systemd/container sandbox**, **network**, rồi **quyền của database/API**. Không bật quyền root ngay khi thấy lỗi truy cập.

## 25. Quy trình thay đổi quyền và kiểm soát rollback

Hardening có thể làm một chức năng ít dùng ngừng hoạt động. Vì vậy, thay đổi quyền nên theo quy trình:

1. Inventory process, cổng, thư mục, JDK, WAR, TLS key, DB/network dependencies.
2. Ghi nhận quyền hiện tại, owner/group và danh sách service account.
3. Tạo service account mới hoặc chuẩn hóa tài khoản có sẵn.
4. Cấp quyền đọc/ghi theo ma trận đã được phê duyệt.
5. Tách quyền deploy khỏi quyền runtime.
6. Kiểm thử trong staging với cùng app, workload và cấu hình.
7. Bật sandbox từng bước, quan sát lỗi deny trong log/audit.
8. Triển khai rolling/canary nếu nhiều node; giữ bản unit và ACL trước thay đổi.
9. Kiểm tra request thực, TLS, session, JNDI, JSP, upload, log và shutdown.
10. Nếu lỗi, rollback **thay đổi cấu hình có phạm vi rõ ràng**; không dùng `chmod 777` hoặc root làm phương án khẩn cấp mặc định.
11. Ghi lại owner, exception được phê duyệt và lịch review quyền.

Mọi ngoại lệ — ví dụ Tomcat cần quyền ghi webapps vì ứng dụng dùng Manager — nên có lý do kỹ thuật, người chịu trách nhiệm và biện pháp giảm thiểu tương ứng.

## 26. Checklist tài khoản Tomcat quyền tối thiểu

- [ ] Tomcat chạy bằng dedicated non-root Linux user hoặc dedicated Windows service identity.
- [ ] Account không thuộc nhóm quản trị, không có sudo chung hoặc quyền interactive không cần thiết.
- [ ] Tài khoản deploy/ops khác với tài khoản chạy JVM.
- [ ] `CATALINA_HOME/bin` và `lib` không writable bởi runtime account.
- [ ] `CATALINA_BASE/conf` và file service unit không writable bởi runtime account.
- [ ] WAR/artifact được bảo vệ khỏi sửa đổi bởi process khi dùng mô hình immutable.
- [ ] `logs`, `temp`, `work` có quyền ghi chính xác và đủ dung lượng.
- [ ] Thư mục upload/runtime được cấp riêng, không nằm trong vùng deploy executable.
- [ ] TLS private key/keystore chỉ được đọc bởi account và nhóm thực sự cần thiết.
- [ ] Không lưu password/secret trong file world-readable, Git hoặc log.
- [ ] Không dùng root chỉ để bind port 443; ưu tiên reverse proxy hoặc capability có kiểm soát nếu bắt buộc.
- [ ] Kiểm tra systemd `User`/`Group`, UMask, NoNewPrivileges và sandbox phù hợp.
- [ ] Nếu có nhiều instance/tenant không tin nhau, đánh giá tách UID/process/container.
- [ ] Không coi Webapp ClassLoader là security boundary giữa các ứng dụng.
- [ ] Đã xem xét SELinux/AppArmor, ACL, firewall/egress và policy của container.
- [ ] DB principal/JNDI credential áp dụng least privilege riêng.
- [ ] Đã kiểm tra process Java thực tế chạy bằng đúng user, không có instance root còn sót.
- [ ] Đã kiểm thử cả những thao tác cần thành công và những thao tác bắt buộc bị từ chối.
- [ ] Có monitoring, audit log, kế hoạch rollback và review quyền định kỳ.

**Tài khoản chạy Tomcat chỉ nên có quyền đủ để đọc ứng dụng và cấu hình, sử dụng những bí mật được cấp, nghe các cổng được phép và ghi dữ liệu runtime được chỉ định.** Khi binary, cấu hình và artifact thuộc quyền quản lý của deployer, còn runtime bị giới hạn bởi service account, filesystem ACL, systemd sandbox và network policy, hệ thống sẽ giảm đáng kể khả năng một lỗi ứng dụng lan thành sự cố trên toàn máy chủ.
