# Quyền tệp và lỗi truy cập khi triển khai

Tomcat cần quyền đọc cấu hình và ứng dụng, đồng thời cần quyền ghi vào một số thư mục runtime để khởi động, triển khai và phục vụ request. Nếu tài khoản chạy Tomcat không đọc được WAR, không đi qua được thư mục cha, không tạo được thư mục `work` hoặc `temp`, hay không ghi được log, ứng dụng có thể không deploy hoặc instance có thể khởi động không đầy đủ.

Khi điều tra lỗi truy cập, cần phân biệt tài khoản triển khai artifact với tài khoản chạy Tomcat. Tài khoản CI/CD hoặc quản trị viên có thể cần quyền ghi vào `webapps` để chép WAR; tài khoản runtime thường chỉ cần đọc artifact và có quyền ghi vào những thư mục mà Tomcat hoặc ứng dụng thực sự sử dụng. Cấp quyền quá rộng như `777` hoặc chạy Tomcat bằng tài khoản `root` che lấp lỗi cấu hình và làm tăng hậu quả khi ứng dụng bị khai thác.

## 1. Tomcat truy cập những loại tệp nào?

Một instance Tomcat thường có các thư mục quan trọng trong `CATALINA_BASE`:

```text
CATALINA_BASE/
├── bin/        # script hoặc công cụ riêng của instance nếu có
├── conf/       # server.xml, context.xml, logging.properties...
├── lib/        # thư viện cấp instance nếu được sử dụng
├── logs/       # log của Tomcat và access log
├── temp/       # file tạm của JVM/container
├── webapps/    # WAR và ứng dụng đã giải nén
└── work/       # dữ liệu làm việc sinh ra khi chạy ứng dụng
```

Tomcat và ứng dụng có các nhu cầu truy cập khác nhau:

| Đường dẫn / tài nguyên | Quyền thường cần cho tài khoản runtime | Lý do |
|---|---|---|
| `conf/` và các file cấu hình | Đọc; chỉ ghi khi quy trình vận hành yêu cầu sửa tại runtime | Tomcat đọc cấu hình khi khởi động hoặc triển khai |
| `lib/` | Đọc và đi qua thư mục | JVM/Tomcat nạp thư viện cấp instance |
| `webapps/*.war` | Đọc và đi qua thư mục cha | Tomcat đọc archive để triển khai ứng dụng |
| Thư mục ứng dụng đã giải nén | Đọc và đi qua thư mục; ghi chỉ khi ứng dụng thật sự cần | Tomcat/ứng dụng đọc class, resource và static content |
| `work/` | Ghi, đọc và tạo thư mục con | Tomcat sinh dữ liệu làm việc như nội dung biên dịch JSP |
| `temp/` | Ghi, đọc và tạo/xóa file tạm | Container, JVM hoặc ứng dụng có thể tạo file tạm |
| `logs/` | Ghi, tạo file và xoay log theo cấu hình | Tomcat cần ghi log runtime và access log |
| Thư mục upload hoặc dữ liệu ứng dụng | Theo đúng chức năng; thường cần ghi | Ứng dụng lưu file, báo cáo hoặc dữ liệu tạm |
| Keystore/private key | Đọc có giới hạn | Tomcat cần đọc chứng thư và khóa khi kết thúc TLS |

Không phải mọi instance đều dùng đủ mọi thư mục hoặc cần cùng một mức quyền. Ví dụ, ứng dụng không upload file thì tài khoản runtime không cần quyền ghi vào `webapps` chỉ để phục vụ request. Một ứng dụng ghi file vào vùng lưu trữ riêng cần quyền tại vùng đó, không nên biến toàn bộ thư mục triển khai thành nơi lưu dữ liệu nghiệp vụ.

## 2. Phân biệt tài khoản deploy và tài khoản runtime

Trong production, thường có ít nhất hai danh tính:

- **Tài khoản triển khai:** CI/CD agent hoặc người vận hành dùng để chép WAR, cập nhật cấu hình được phép hoặc gọi quy trình deploy.
- **Tài khoản runtime:** user/service account mà systemd, Windows Service hoặc container dùng để chạy JVM Tomcat.

Hai danh tính này không cần giống nhau. Một mô hình quyền tối thiểu thường như sau:

| Tác vụ | Tài khoản triển khai | Tài khoản runtime Tomcat |
|---|---|---|
| Đọc artifact trước khi triển khai | Có | Không nhất thiết |
| Ghi WAR vào thư mục staging/deploy | Có | Không nhất thiết |
| Đọc WAR đã triển khai | Có thể | Có |
| Ghi `conf/` | Chỉ theo quy trình cấu hình được duyệt | Thường không cần |
| Ghi `logs/`, `temp/`, `work/` | Không cần | Có |
| Ghi `webapps/` | Có nếu triển khai bằng cách copy artifact | Chỉ khi cơ chế deploy/unpack cần |
| Dừng/khởi động service | Quyền vận hành được giới hạn | Tiến trình chạy dưới service account |

Nếu dùng Tomcat Manager để deploy từ xa, quyền triển khai được cấp qua tài khoản quản trị Manager và endpoint quản trị. Điều đó không có nghĩa tiến trình Tomcat cần chạy bằng tài khoản có quyền ghi toàn hệ thống. Cần bảo vệ endpoint Manager, giới hạn nguồn truy cập và dùng role tối thiểu.

## 3. Quyền đọc file và quyền đi qua thư mục trên Linux/Unix

Trên hệ thống POSIX, quyền `r`, `w`, `x` có ý nghĩa khác nhau tùy file hay directory:

| Quyền | Với file | Với thư mục |
|---|---|---|
| `r` | Đọc nội dung file | Liệt kê tên các mục trong thư mục |
| `w` | Sửa nội dung file | Tạo, xóa hoặc đổi tên mục bên trong, nếu có quyền cần thiết trên thư mục |
| `x` | Thực thi file nếu định dạng và quyền cho phép | Đi qua/truy cập mục con khi biết tên đường dẫn |

Để Tomcat đọc `/srv/tomcat/orders/webapps/orders.war`, tài khoản runtime cần quyền đọc file WAR và quyền `x` trên từng thư mục cha của đường dẫn, ví dụ `/srv`, `/srv/tomcat`, `/srv/tomcat/orders` và `webapps`. Chỉ cấp `r` cho file mà không có quyền traverse ở thư mục cha vẫn có thể dẫn đến `Permission denied`.

Ví dụ kiểm tra:

```bash
namei -l /srv/tomcat/orders/webapps/orders.war
ls -ld /srv /srv/tomcat /srv/tomcat/orders/webapps
ls -l /srv/tomcat/orders/webapps/orders.war
```

`namei -l` hữu ích vì hiển thị quyền trên từng thành phần của đường dẫn. Nếu một thư mục cha không cho service account đi qua, Tomcat không thể đọc file dù file cuối có quyền `644`.

## 4. Mô hình quyền POSIX thường dùng

Một cách tổ chức đơn giản là dùng group riêng cho nhóm vận hành và tài khoản service riêng cho Tomcat. Ví dụ:

```bash
sudo groupadd tomcat
sudo useradd --system --home-dir /srv/tomcat --shell /usr/sbin/nologin --gid tomcat tomcat
```

Lệnh trên chỉ minh họa cách tạo user/group trên một số Linux distribution; tùy hệ điều hành, có thể dùng `adduser`, system user management hoặc account đã được chuẩn hóa.

Có thể đặt quyền cơ bản như sau:

```bash
sudo chown -R root:tomcat /opt/apache-tomcat
sudo find /opt/apache-tomcat -type d -exec chmod 750 {} \;
sudo find /opt/apache-tomcat -type f -exec chmod 640 {} \;

sudo chown -R tomcat:tomcat /srv/tomcat/orders
sudo chmod 750 /srv/tomcat/orders
sudo chmod 750 /srv/tomcat/orders/logs
sudo chmod 750 /srv/tomcat/orders/temp
sudo chmod 750 /srv/tomcat/orders/work
```

Đây là ví dụ minh họa, không phải lệnh áp dụng nguyên xi cho mọi bản cài. Nếu script trong `CATALINA_HOME/bin` cần thực thi trực tiếp, phải giữ quyền execute phù hợp cho script; lệnh `find ... -type f -exec chmod 640` ở ví dụ trên sẽ loại quyền execute, nên với bản cài thực tế cần đặt lại quyền cho script được gọi. Ví dụ:

```bash
sudo chmod 750 /opt/apache-tomcat/bin/*.sh
```

Nếu `CATALINA_HOME` do root sở hữu và chỉ đọc bởi group `tomcat`, runtime account có thể nạp thư viện và chạy script mà không có quyền sửa bộ cài. `CATALINA_BASE` có thể thuộc `tomcat:tomcat` hoặc được chia quyền theo từng thư mục. Nên tách cấu hình read-only khỏi các vùng runtime writable để giảm rủi ro.

Không dùng `chmod -R 777` để “sửa nhanh” lỗi triển khai. Quyền ghi cho mọi user có thể cho phép sửa WAR, thay cấu hình, cấy mã hoặc xóa log. Hãy xác định user/group thực sự của tiến trình và cấp quyền đúng thư mục.

## 5. Quyền ghi vào `work`, `temp` và `logs`

Tomcat thường cần quyền ghi vào các thư mục runtime:

- `work/`: dữ liệu làm việc theo Context, ví dụ file được sinh khi biên dịch JSP.
- `temp/`: file tạm do container, JVM hoặc ứng dụng tạo.
- `logs/`: log của Catalina, localhost, access log hoặc các logger được cấu hình ghi vào đây.

Nếu các thư mục này không tồn tại, Tomcat hoặc script/service manager có thể tạo chúng tùy cách cài đặt. Trong production, nên tạo sẵn với owner/group và quyền rõ ràng để tránh lỗi lúc startup.

Ví dụ:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 \
  /srv/tomcat/orders/logs \
  /srv/tomcat/orders/temp \
  /srv/tomcat/orders/work
```

Nếu log được chuyển sang journald hoặc stdout, Tomcat có thể không cần ghi file log tại `CATALINA_BASE/logs` cho một số logger; tuy nhiên, hãy kiểm tra từng handler và access log. Nếu ứng dụng tự ghi file, cần xác định chính xác đường dẫn và cấp quyền ở vùng dữ liệu ứng dụng.

Khi `work/` hoặc `temp/` bị đầy, lỗi có thể biểu hiện như không biên dịch được JSP, không ghi được multipart file, không tạo được file tạm hoặc ứng dụng deploy thất bại. Cần kiểm tra cả quyền truy cập và dung lượng/inode, vì `Permission denied` và `No space left on device` có nguyên nhân khác nhau.

## 6. Quyền trên `webapps`, WAR và thư mục ứng dụng

Quyền cần thiết phụ thuộc cách triển khai:

### 6.1. Copy WAR vào `appBase`

Nếu CI/CD copy `orders.war` vào `CATALINA_BASE/webapps`, tài khoản deploy cần quyền ghi vào thư mục đích. Tài khoản runtime cần đọc WAR và đi qua các thư mục cha.

Nếu `unpackWARs="true"`, Tomcat giải nén WAR thành thư mục ứng dụng. Trong mô hình này, tài khoản runtime thường cần quyền tạo và ghi vào thư mục `appBase` để tạo nội dung giải nén. Nếu không có quyền, WAR có thể tồn tại nhưng ứng dụng không được unpack hoặc deploy đúng.

Nếu `unpackWARs="false"`, Tomcat có thể chạy trực tiếp từ WAR theo cơ chế hỗ trợ của phiên bản; nhu cầu ghi vào `appBase` để giải nén không còn giống trường hợp trên. Tuy nhiên, Tomcat vẫn cần quyền đọc archive và quyền ghi vào các thư mục runtime như `work`/`temp`.

### 6.2. Deploy thư mục ứng dụng đã giải nén

Nếu artifact được triển khai thành thư mục, runtime cần quyền đọc class, resource và static content. Chỉ cấp quyền ghi vào thư mục đó khi ứng dụng hoặc cơ chế deploy thực sự cần ghi. Nhiều ứng dụng nên coi nội dung deploy là bất biến sau khi phát hành.

### 6.3. Deploy qua Manager

Tomcat Manager có thể ghi WAR hoặc thao tác deploy theo quyền của tiến trình Tomcat. Vì vậy, nếu Manager được dùng để deploy artifact, tài khoản runtime có thể cần quyền ghi vào `appBase` và giải nén tùy chế độ triển khai. Đây là một lý do cần cân nhắc giữa deploy trực tiếp qua Manager và pipeline copy artifact theo quyền tách biệt.

## 7. `autoDeploy`, `deployOnStartup` và `unpackWARs`

Ba thuộc tính Host ảnh hưởng đến cách Tomcat phát hiện và triển khai ứng dụng:

| Thuộc tính | Ý nghĩa vận hành | Hệ quả liên quan quyền |
|---|---|---|
| `deployOnStartup` | Triển khai ứng dụng đã có trong `appBase` khi Host khởi động | Runtime cần đọc WAR/thư mục; nếu unpack, cần ghi vùng giải nén |
| `autoDeploy` | Theo dõi và triển khai thay đổi trong khi Tomcat đang chạy theo cơ chế Host | Cần xem xét quyền đọc, tạo/xóa file và quyền ghi nếu thao tác deploy cần unpack |
| `unpackWARs` | Giải nén WAR thành thư mục ứng dụng hay chạy từ WAR | Khi bật, cần khả năng ghi vào `appBase` để tạo nội dung giải nén |

Ví dụ:

```xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
```

Các giá trị này minh họa. Khi thiết kế production, cần cân nhắc có thực sự cần hot deploy hay không. Nếu pipeline triển khai kiểm soát restart/rollout và artifact bất biến, có thể tắt `autoDeploy` để giảm thay đổi filesystem ngoài kế hoạch. Việc tắt một thuộc tính không tự giải quyết mọi quyền truy cập; vẫn phải đảm bảo Tomcat đọc được cấu hình và ứng dụng.

## 8. Quyền đối với cấu hình, thư viện và keystore

Tài khoản runtime thường chỉ cần đọc các file cấu hình và thư viện:

- `conf/server.xml`, `context.xml`, `web.xml` mặc định và `logging.properties`.
- Các file cấu hình ứng dụng được cấp qua filesystem.
- Thư viện cấp Tomcat trong `lib/` và thư viện của ứng dụng.
- Keystore/truststore được Connector hoặc ứng dụng tham chiếu.

Không nên để service account có quyền sửa `server.xml` hoặc file cấu hình bảo mật nếu runtime không cần. Nếu một ứng dụng bị khai thác, quyền ghi vào cấu hình hoặc thư viện có thể cho phép kẻ tấn công duy trì truy cập qua lần restart tiếp theo.

Keystore chứa private key cần quyền đọc rất hạn chế. Ví dụ trên Linux, có thể đặt owner root và group riêng cho Tomcat, chỉ cấp đọc cho group đó:

```bash
sudo chown root:tomcat /etc/tomcat/tls/server.p12
sudo chmod 640 /etc/tomcat/tls/server.p12
```

Thư mục cha của keystore cũng phải cho Tomcat traverse nhưng không nên cho mọi user đọc. Mật khẩu keystore nên được cung cấp bằng cơ chế secret/configuration management phù hợp; không commit vào repository hoặc ghi vào log.

## 9. Windows NTFS ACL và tài khoản Windows Service

Trên Windows, quyền được kiểm soát bằng ACL của NTFS. Tomcat Windows Service thường chạy dưới một tài khoản service cụ thể; quyền của người dùng đang đăng nhập tương tác không nhất thiết là quyền của service.

Khi gặp lỗi access denied, cần xác định:

1. Service đang chạy dưới tài khoản nào trong tab Log On của Windows Services hoặc cấu hình Procrun.
2. Tài khoản đó có quyền Read & Execute trên `CATALINA_HOME`, `CATALINA_BASE/conf`, WAR và thư mục ứng dụng hay không.
3. Tài khoản đó có quyền Modify trên `logs`, `temp`, `work` và các vùng dữ liệu cần ghi hay không.
4. Tất cả thư mục cha có quyền traverse/list phù hợp hay không.
5. File keystore, certificate và secret có ACL giới hạn đúng tài khoản hay không.

Có thể kiểm tra ACL bằng PowerShell:

```powershell
Get-Acl 'D:\Tomcat\orders\webapps\orders.war' | Format-List
Get-Acl 'D:\Tomcat\orders\work' | Format-List
icacls 'D:\Tomcat\orders\webapps\orders.war'
icacls 'D:\Tomcat\orders\work'
```

Ví dụ cấp quyền Modify cho tài khoản service trên thư mục runtime:

```powershell
icacls 'D:\Tomcat\orders\logs' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
icacls 'D:\Tomcat\orders\temp' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
icacls 'D:\Tomcat\orders\work' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
```

Tên service account trong ví dụ chỉ là minh họa. Thay bằng danh tính thực tế của Windows Service. `(OI)(CI)` áp dụng kế thừa cho file và thư mục con; `M` là Modify. Không cấp `Full Control` nếu service chỉ cần đọc/ghi runtime.

Không chạy service bằng `LocalSystem` chỉ để vượt qua lỗi ACL. Hãy dùng tài khoản service chuyên dụng hoặc virtual service account và cấp quyền tối thiểu trên đúng đường dẫn.

## 10. SELinux và AppArmor có thể chặn dù mode bit đã đúng

Trên Linux, quyền POSIX không phải lớp kiểm soát duy nhất. SELinux hoặc AppArmor có thể từ chối truy cập dù `ls -l` cho thấy owner/group và mode bit hợp lệ.

Với SELinux, kiểm tra context và audit log:

```bash
ls -Z /srv/tomcat/orders/webapps/orders.war
ls -Zd /srv/tomcat/orders/logs
getenforce
sudo ausearch -m AVC -ts recent
```

Nếu file được đặt trong một thư mục tùy chỉnh, context SELinux có thể không phù hợp với policy của dịch vụ. Hãy cấu hình file context bền vững bằng `semanage fcontext` và áp dụng bằng `restorecon` theo policy của distribution. Không tắt SELinux hoặc dùng `setenforce 0` như cách sửa production.

Với AppArmor, kiểm tra profile gắn với tiến trình Java/Tomcat và log kernel/audit để tìm denial. Cập nhật profile để cho phép đúng đường dẫn cần thiết; tránh chuyển profile sang complain/disable lâu dài chỉ để bỏ qua lỗi.

## 11. Quyền trong container và volume mount

Khi chạy Tomcat trong Docker hoặc Kubernetes, quyền file phụ thuộc cả image và volume mount:

- Image có thể khai báo user runtime không phải root.
- Bind mount từ host giữ ownership/mode/ACL của filesystem host.
- Persistent volume có thể được mount với UID/GID khác với user trong image.
- `readOnlyRootFilesystem` có thể làm các đường dẫn mặc định không ghi được.
- `runAsUser`, `runAsGroup` và `fsGroup` ảnh hưởng quyền truy cập volume trong Kubernetes, tùy loại volume và driver.

Ví dụ Pod security context:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: tomcat
      image: example/tomcat-app:1.0
      securityContext:
        readOnlyRootFilesystem: true
```

Ví dụ này cần volume writable được mount vào các đường dẫn Tomcat cần ghi, chẳng hạn `logs`, `temp`, `work` hoặc vùng upload. `fsGroup` không bảo đảm mọi loại volume/CSI driver đều tự thay đổi ownership theo cùng một cách; kiểm tra hành vi của storage driver và quyền thực tế bên trong container.

Nếu `readOnlyRootFilesystem: true`, không ghi vào image filesystem. Tách các vùng writable thành volume hoặc `emptyDir` phù hợp. Không mount một volume rộng có quyền ghi vào toàn bộ `CATALINA_BASE` nếu chỉ cần ghi một vài thư mục con.

## 12. Quyền file không thay thế quyền truy cập ứng dụng

Quyền filesystem kiểm soát tiến trình Tomcat có thể đọc, ghi hoặc thực thi file trên máy. Authentication và authorization của web application kiểm soát người dùng HTTP được phép truy cập endpoint hoặc dữ liệu nào. Hai lớp này giải quyết các ranh giới khác nhau.

Ví dụ:

- Tomcat có thể đọc `WEB-INF/classes` để nạp class; điều đó không có nghĩa client có thể tải trực tiếp file class qua HTTP.
- Một user có quyền truy cập URL `/admin` theo security constraint không đồng nghĩa tài khoản hệ điều hành của Tomcat có quyền quản trị máy.
- HTTP 403 có thể do ứng dụng từ chối quyền, Valve/RemoteAddrValve chặn IP, proxy policy hoặc static resource bị từ chối; không mặc định đó là lỗi NTFS/POSIX.
- `Permission denied` trong log JVM thường liên quan filesystem hoặc security policy của OS; cần đọc exception và đường dẫn cụ thể.

Không khắc phục lỗi authorization bằng cách chmod rộng thư mục. Cũng không khắc phục lỗi filesystem bằng cách cấp thêm role Manager cho user HTTP.

## 13. Quy trình điều tra `Permission denied` khi deploy

Khi Tomcat báo không thể đọc WAR, tạo thư mục hoặc ghi file, hãy đi theo trình tự:

1. **Xác định đúng tiến trình:** PID, service name, user/group hoặc Windows service account.
2. **Xác định đúng instance:** `CATALINA_HOME`, `CATALINA_BASE`, `appBase`, `docBase` và đường dẫn tuyệt đối trong log.
3. **Xác định thao tác bị từ chối:** open/read, create/write, rename/delete, execute hoặc traverse.
4. **Kiểm tra đường dẫn từng cấp:** quyền file và mọi thư mục cha.
5. **Kiểm tra lớp policy bổ sung:** SELinux, AppArmor, NTFS ACL, container security context, read-only mount.
6. **Kiểm tra dung lượng và inode:** tránh nhầm lỗi đầy filesystem với lỗi quyền.
7. **Kiểm tra cách deploy:** copy WAR, unpackWARs, autoDeploy, Manager hoặc deployment tool.
8. **Cấp quyền tối thiểu cho đúng user và thư mục:** tránh thay đổi toàn cây thư mục nếu không cần.
9. **Thử lại bằng đúng tài khoản runtime:** không chỉ kiểm tra bằng user quản trị đang đăng nhập.
10. **Xác minh deploy và quyền sau triển khai:** đọc log, kiểm tra Context state và gọi health endpoint.

Trên Linux, một số lệnh chẩn đoán:

```bash
ps -o user,group,pid,cmd -p <TOMCAT_PID>
namei -l /srv/tomcat/orders/webapps/orders.war
stat /srv/tomcat/orders/webapps/orders.war
df -h /srv/tomcat/orders
df -i /srv/tomcat/orders
```

Thay `<TOMCAT_PID>` bằng PID thực tế. Không chạy `chmod` hoặc `chown` trước khi xác định đường dẫn và tài khoản sở hữu; thay đổi quyền sai có thể ảnh hưởng nhiều instance.

## 14. Các lỗi thường gặp và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `Permission denied` khi đọc WAR | Runtime không có quyền đọc file hoặc traverse thư mục cha | Kiểm tra user tiến trình, `namei -l`, owner/group và ACL |
| WAR có trong `webapps` nhưng không deploy | `appBase` sai, quyền đọc thiếu, XML lỗi hoặc deploy scan chưa chạy | Đọc log Host/Context, xác nhận `appBase`, quyền và tên WAR |
| Không giải nén được WAR | `unpackWARs=true` nhưng runtime không ghi được `appBase` | Kiểm tra quyền tạo thư mục và dung lượng filesystem |
| Không tạo được JSP work file | `work/` không writable hoặc disk đầy | Kiểm tra owner, mode, ACL, `df -h`, inode và log Jasper |
| Tomcat khởi động nhưng không ghi log | `logs/` không writable hoặc logger trỏ sang đường dẫn khác | Kiểm tra handler, đường dẫn log và quyền runtime account |
| Multipart upload thất bại | `temp/` hoặc multipart `location` không writable/đầy | Kiểm tra Servlet multipart config, temp directory, quota và disk |
| Chạy tay được nhưng Windows Service lỗi | Service chạy bằng tài khoản khác với user tương tác | Kiểm tra tab Log On, Procrun và NTFS ACL |
| Mode bit đúng nhưng Linux vẫn từ chối | SELinux/AppArmor policy chặn | Kiểm tra audit log và security context |
| Container báo read-only filesystem | `readOnlyRootFilesystem` hoặc volume mount read-only | Kiểm tra mount, securityContext và writable volume |
| Deploy lỗi sau khi đổi quyền | File/dir bị đổi owner, mất execute bit hoặc ACL inheritance sai | So sánh quyền trước/sau, phục hồi quyền đúng theo từng loại tài nguyên |
| HTTP 403 khi tải tài nguyên | Có thể do security constraint, proxy/Valve hoặc file access | Kiểm tra access log, app security và log filesystem trước khi kết luận |

## 15. Quyền tệp và quy trình deploy an toàn

Một quy trình triển khai có kiểm soát nên tách staging khỏi thư mục đang phục vụ:

1. CI/CD tạo WAR và kiểm tra checksum/signature.
2. Artifact được chuyển vào thư mục staging chỉ tài khoản deploy được ghi.
3. Quy trình triển khai xác minh artifact, version và cấu hình.
4. WAR được đưa vào vị trí deploy theo cơ chế được chọn; thao tác thay file nên tránh để Tomcat đọc một archive đang copy dở.
5. Tomcat triển khai artifact và tạo thư mục giải nén nếu cấu hình yêu cầu.
6. Health check xác nhận Context hoạt động.
7. Giữ lại artifact phiên bản trước để rollback theo quy trình.

Nếu copy file vào `appBase`, nên copy sang file tạm trên cùng filesystem rồi rename nguyên tử khi thao tác và nền tảng hỗ trợ. Không thay file đang được Tomcat đọc bằng cách ghi đè từng byte lên archive hiện tại. Việc rename atomic và lock file có semantics khác nhau giữa filesystem, Windows và network share; kiểm thử trên môi trường triển khai thật.

Không cho tài khoản runtime sửa source code hoặc thư viện đã deploy sau khi ứng dụng khởi động. Nếu ứng dụng cần ghi dữ liệu, tạo một vùng riêng như `/var/lib/myapp/data` và cấp quyền rõ ràng cho user service. Điều này giúp tách code bất biến khỏi dữ liệu thay đổi.

## 16. Checklist quyền tối thiểu cho production

- Tomcat chạy dưới tài khoản service riêng, không phải root/Administrator nếu không có yêu cầu đặc biệt.
- `CATALINA_HOME` và thư viện runtime chỉ cần đọc/execute; không writable bởi user không tin cậy.
- `conf/` chỉ cho nhóm vận hành thay đổi; service account chủ yếu cần đọc.
- WAR và thư mục ứng dụng được runtime đọc; chỉ cấp quyền ghi `appBase` khi cơ chế deploy/unpack cần.
- `logs/`, `temp/`, `work/` có quyền ghi đúng service account.
- Thư mục upload/data tách khỏi web root và có quota/retention.
- Keystore/private key chỉ readable bởi tài khoản hoặc group cần thiết.
- Mọi thư mục cha cho phép traverse đúng user/group.
- SELinux/AppArmor và NTFS ACL được cấu hình thay vì vô hiệu hóa.
- Container mount writable đúng vị trí; image filesystem có thể read-only.
- Không dùng `chmod 777`, `Full Control` hoặc quyền ghi toàn cây làm giải pháp mặc định.
- Có kiểm thử deploy, redeploy, restart, rollback và log rotation bằng đúng service account.

## 17. Tự kiểm tra kiến thức

1. Phân biệt quyền của tài khoản deploy và tài khoản runtime Tomcat.
2. Vì sao đọc được file WAR vẫn có thể thất bại nếu một thư mục cha thiếu quyền execute/traverse?
3. Tomcat cần quyền ghi vào `work`, `temp` và `logs` để làm gì?
4. Khi `unpackWARs=true`, vì sao runtime có thể cần quyền ghi vào `appBase`?
5. Điều gì khác nhau về quyền khi triển khai WAR và thư mục ứng dụng đã giải nén?
6. Vì sao `chmod 777` không phải cách sửa lỗi triển khai an toàn?
7. Một Tomcat chạy tốt trong terminal nhưng lỗi khi chạy Windows Service. Cần xác định những thông tin nào?
8. Vì sao SELinux có thể từ chối truy cập dù mode bit POSIX cho phép?
9. Khi bật `readOnlyRootFilesystem` trong Kubernetes, cần mount writable vào những thư mục nào?
10. Phân biệt HTTP 403 do authorization với `Permission denied` do filesystem.

## 18. Kết luận

Quyền tệp khi triển khai Tomcat phải được thiết kế theo danh tính thực sự chạy tiến trình và thao tác mà từng thư mục phục vụ. Runtime thường cần đọc cấu hình, thư viện và ứng dụng; cần ghi vào `logs`, `temp`, `work` và vùng dữ liệu được cấp. Quyền ghi `appBase` chỉ cần khi cơ chế triển khai hoặc giải nén WAR yêu cầu. Trên Linux cần xét cả quyền traverse của thư mục cha và SELinux/AppArmor; trên Windows cần kiểm tra NTFS ACL của đúng service account; trong container phải tính đến UID/GID và volume mount. Cấp quyền tối thiểu, tách artifact khỏi dữ liệu và kiểm thử bằng đúng tài khoản service giúp triển khai ổn định mà vẫn giữ được ranh giới bảo mật.
